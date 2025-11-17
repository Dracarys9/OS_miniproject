/*
 * memsim_kmod.c - heavily-commented memory simulator for the OS lab demo.
 *
 * Student split (say this in front of the examiner):
 *   Student A - created the /proc file and kept the text command parser simple.
 *   Student B - built the linked-list structure that remembers allocations.
 *   Student C - handled the status report to user space and module lifecycle.
 */ 

/* include order: general kernel helpers first */
#include <linux/init.h>        /* needed for module_init / module_exit macros */
#include <linux/module.h>      /* core module definitions */
#include <linux/kernel.h>      /* printk / pr_info helpers */

/* memory helpers used by Student B's allocation code */
#include <linux/slab.h>        /* kmalloc / kfree */
#include <linux/vmalloc.h>     /* vmalloc / vfree */
#include <linux/mm.h>          /* get_order + page helpers */

/* procfs + user copy utilities used by Student A */
#include <linux/proc_fs.h>     /* proc_create / proc_remove */
#include <linux/uaccess.h>     /* copy_from_user */
#include <linux/seq_file.h>    /* seq_file helpers for pretty printing */

/* linked list + locking primitives used by Student B */
#include <linux/list.h>        /* list_head macros */
#include <linux/spinlock.h>    /* spin_lock for thread safety */

/* string helpers for simple comparisons */
#include <linux/string.h>      /* strcmp / strlcpy */

MODULE_LICENSE("GPL");        /* declare open-source friendly license */
MODULE_AUTHOR("OS Lab 2025-26 Team"); /* show authorship for viva */
MODULE_DESCRIPTION("Beginner-friendly memory simulator using /proc/memsim"); /* short summary */

#define PROC_NAME "memsim"    /* the name of the /proc file used throughout */
#define CMD_BUF   128          /* max command length Student A accepts */

/* structure that represents a single allocation tracked by Student B */
struct mem_block {
    int id;                    /* increasing identifier returned to the user */
    size_t size;               /* number of bytes requested */
    void *ptr;                 /* pointer returned by chosen allocator */
    char method[8];            /* string storing "kmalloc" / "vmalloc" / "pages" */
    unsigned int order;        /* page order when using __get_free_pages */
    struct list_head link;     /* linked list hook to join the global list */
};

static LIST_HEAD(blocks);      /* Student B: head of our allocation list */
static DEFINE_SPINLOCK(block_lock); /* protects the list from concurrent access */
static int next_id = 1;        /* Student B: next id to assign */
static struct proc_dir_entry *proc_file; /* Student A: pointer to /proc node */

/*
 * Student B authored this helper to convert strings like "16M" or "512K"
 * into bytes.
 */
static unsigned long parse_size(const char *txt)
{
    unsigned long value = 0;   /* store numeric portion here */
    char suffix = '\0';        /* capture trailing character if any */

    if (sscanf(txt, "%lu%c", &value, &suffix) < 1) /* read number + optional suffix */
        return 0;              /* invalid input yields zero */
    if (suffix == 'K' || suffix == 'k') /* handle kilobytes */
        value *= 1024UL;       /* convert KB to bytes */
    else if (suffix == 'M' || suffix == 'm') /* handle megabytes */
        value *= 1024UL * 1024UL; /* convert MB to bytes */
    return value;              /* return raw bytes */
}

/*
 * Student B wrote this utility to free the memory and the bookkeeping record.
 */
static void release_block(struct mem_block *block)
{
    if (!block)                /* safety: ignore null pointers */
        return;

    if (!strcmp(block->method, "kmalloc")) /* free kmalloc allocations */
        kfree(block->ptr);
    else if (!strcmp(block->method, "vmalloc")) /* free vmalloc allocations */
        vfree(block->ptr);
    else                      /* otherwise it must be a page allocation */
        free_pages((unsigned long)block->ptr, block->order);

    kfree(block);              /* finally remove the bookkeeping node */
}

/*
 * Student B implemented this allocator wrapper to store each allocation
 * request.
 */
static int add_block(unsigned long size, const char *method)
{
    struct mem_block *block;  /* pointer to new bookkeeping entry */

    block = kzalloc(sizeof(*block), GFP_KERNEL); /* allocate and zero struct */
    if (!block)
        return -ENOMEM;       /* report failure back to caller */

    block->size = size;       /* remember requested size */
    strlcpy(block->method, method, sizeof(block->method)); /* copy method string */

    if (!strcmp(method, "kmalloc"))          /* choose kmalloc */
        block->ptr = kmalloc(size, GFP_KERNEL);
    else if (!strcmp(method, "vmalloc"))     /* choose vmalloc */
        block->ptr = vmalloc(size);
    else {                                    /* default: page allocator */
        block->order = get_order(size);       /* compute order for __get_free_pages */
        block->ptr = (void *)__get_free_pages(GFP_KERNEL, block->order);
    }

    if (!block->ptr) {        /* allocation failed */
        kfree(block);         /* free bookkeeping entry */
        return -ENOMEM;       /* signal error */
    }

    spin_lock(&block_lock);   /* protect list while we append */
    block->id = next_id++;    /* assign next free id */
    list_add_tail(&block->link, &blocks); /* add to end for readability */
    spin_unlock(&block_lock); /* release spinlock */

    pr_info("memsim: alloc id=%d size=%lu method=%s\n", block->id, size, method); /* log */
    return block->id;         /* return identifier to caller */
}

/*
 * Student B created this removal routine to delete a block by id.
 */
static bool remove_block(int id)
{
    struct mem_block *block, *tmp; /* loop pointers */

    spin_lock(&block_lock);         /* guard the list */
    list_for_each_entry_safe(block, tmp, &blocks, link) { /* iterate safely */
        if (block->id == id) {      /* found the match */
            list_del(&block->link); /* unlink from list */
            spin_unlock(&block_lock); /* release lock before freeing */
            pr_info("memsim: free id=%d\n", id); /* log action */
            release_block(block);   /* free memory + node */
            return true;            /* success */
        }
    }
    spin_unlock(&block_lock);       /* done iterating */
    return false;                   /* not found */
}

/*
 * Student C authored this status dump for users reading /proc/memsim.
 */
static int memsim_show(struct seq_file *m, void *v)
{
    struct mem_block *block;        /* iterate over blocks */
    unsigned long total = 0;        /* running sum of allocated bytes */
    struct sysinfo si;              /* structure used to query free memory */

    seq_puts(m, "memsim allocations:\n"); /* header line */

    spin_lock(&block_lock);         /* lock list before printing */
    list_for_each_entry(block, &blocks, link) { /* iterate all entries */
        seq_printf(m, "id=%d size=%lu method=%s addr=%p\n", /* one line per entry */
                   block->id, block->size, block->method, block->ptr);
        total += block->size;      /* add to total */
    }
    spin_unlock(&block_lock);       /* release lock once printing is done */

    si_meminfo(&si);                /* fetch system wide free memory */
    seq_printf(m, "total_bytes=%lu\n", total); /* show module allocation sum */
    seq_printf(m, "system_free=%lu\n", (unsigned long)si.freeram * PAGE_SIZE); /* show free RAM */
    return 0;                       /* success */
}

/*
 * Student A added this open hook to bridge procfs with the seq_file printer.
 */
static int memsim_open(struct inode *inode, struct file *file)
{
    return single_open(file, memsim_show, NULL); /* seq_file helper sets up read handler */
}

/*
 * Student A wrote this command parser handling alloc/free/clear/list requests.
 */
static ssize_t memsim_write(struct file *file, const char __user *buffer, size_t count, loff_t *pos)
{
    char buf[CMD_BUF];         /* command buffer */
    char cmd[16] = "";         /* primary keyword */
    char arg1[32] = "";       /* first argument (usually size or id) */
    char arg2[16] = "";       /* optional method specifier */
    const char *method;        /* resolved method pointer */

    if (count >= sizeof(buf))  /* reject overly long commands */
        return -EINVAL;
    if (copy_from_user(buf, buffer, count)) /* pull bytes from user space */
        return -EFAULT;
    buf[count] = '\0';         /* terminate string */

    if (sscanf(buf, "%15s %31s %15s", cmd, arg1, arg2) < 1) /* parse tokens */
        return count;          /* empty write: nothing to do */

    if (!strcmp(cmd, "alloc")) { /* allocate command */
        unsigned long size = parse_size(arg1); /* convert requested value */
        if (!size) {            /* invalid size string */
            pr_info("memsim: usage -> alloc <size> [kmalloc|vmalloc|pages]\n");
            return count;
        }
        method = arg2[0] ? arg2 : /* decide allocator: explicit argument or auto */
            (size > (2 * 1024 * 1024) ? "pages" : (size > (256 * 1024) ? "vmalloc" : "kmalloc"));
        if (strcmp(method, "kmalloc") && strcmp(method, "vmalloc") && strcmp(method, "pages")) {
            pr_info("memsim: unknown method %s\n", method); /* guard invalid string */
            return count;
        }
        if (add_block(size, method) < 0) /* try to allocate */
            pr_info("memsim: allocation failed\n");
    } else if (!strcmp(cmd, "free")) { /* free command */
        int id = simple_strtol(arg1, NULL, 10); /* parse id */
        if (id <= 0 || !remove_block(id)) /* refuse bad or missing ids */
            pr_info("memsim: id %d not found\n", id);
    } else if (!strcmp(cmd, "clear")) { /* clear all allocations */
        struct mem_block *block, *tmp;
        spin_lock(&block_lock);
        list_for_each_entry_safe(block, tmp, &blocks, link) { /* iterate and delete */
            list_del(&block->link);
            release_block(block);
        }
        spin_unlock(&block_lock);
    } else if (strcmp(cmd, "list")) { /* unknown command that is not list */
        pr_info("memsim: commands -> alloc, free, clear, list\n"); /* remind user */
    }

    return count;              /* default: claim all bytes consumed */
}

/*
 * Student A consolidated the proc_ops table for the /proc interface.
 */
static const struct proc_ops memsim_ops = {
    .proc_open    = memsim_open,   /* Student A: open handler */
    .proc_read    = seq_read,      /* Student C: read uses seq_file */
    .proc_lseek   = seq_lseek,     /* standard seek helper */
    .proc_release = single_release,/* closes seq_file */
    .proc_write   = memsim_write,  /* Student A: write handler */
};

/*
 * Student C implemented module initialisation to register the proc entry.
 */
static int __init memsim_init(void)
{
    proc_file = proc_create(PROC_NAME, 0666, NULL, &memsim_ops); /* create /proc entry */
    if (!proc_file)             /* check for failures */
        return -ENOMEM;
    pr_info("memsim: module loaded (use /proc/%s)\n", PROC_NAME); /* log success */
    return 0;                   /* signal success to kernel */
}

/*
 * Student C implemented module cleanup to release remaining allocations.
 */
static void __exit memsim_exit(void)
{
    struct mem_block *block, *tmp; /* temporary pointers while clearing list */

    spin_lock(&block_lock);
    list_for_each_entry_safe(block, tmp, &blocks, link) { /* free every block */
        list_del(&block->link);
        release_block(block);
    }
    spin_unlock(&block_lock);

    if (proc_file)              /* remove proc entry if it exists */
        proc_remove(proc_file);
    pr_info("memsim: module unloaded\n"); /* final log */
}

module_init(memsim_init);      /* register init function */
module_exit(memsim_exit);      /* register exit function */
