import moviepy
import sys
print('moviepy', moviepy)
try:
    print('moviepy.__file__=', moviepy.__file__)
    import pkgutil
    print('submodules:', list(pkgutil.iter_modules(moviepy.__path__)))
except Exception as e:
    print('error:', e)

try:
    from moviepy.editor import ImageClip
    print('imported moviepy.editor.ImageClip OK')
except Exception as e:
    print('failed to import moviepy.editor:', repr(e))

print('sys.path sample:', sys.path[:5])
