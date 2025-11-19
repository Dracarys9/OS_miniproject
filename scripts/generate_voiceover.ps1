param(
    [string]$InputFile = "video/voiceover.txt",
    [string]$OutputFile = "video/voiceover.wav",
    [int]$Rate = 0,
    [string]$Voice = ""
)

Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($Voice -ne "") {
    try { $synth.SelectVoice($Voice) } catch { Write-Warning "Voice '$Voice' not found." }
}
$synth.Rate = $Rate

if (-Not (Test-Path $InputFile)) {
    Write-Error "Input file '$InputFile' not found. Create video/voiceover.txt first."
    exit 1
}

$text = Get-Content -Raw -Path $InputFile
$synth.SetOutputToWaveFile($OutputFile)
$synth.Speak($text)
$synth.Dispose()
Write-Host "Saved voiceover to $OutputFile"

# Example usage:
# .\scripts\generate_voiceover.ps1 -InputFile "video/voiceover.txt" -OutputFile "video/voiceover.wav" -Rate -1
# To list installed voices: run in PowerShell:
# Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }
