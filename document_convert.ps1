param([Parameter(Mandatory=$true)][string]$Source,[Parameter(Mandatory=$true)][string]$Output,[Parameter(Mandatory=$true)][int]$Format)
$ErrorActionPreference='Stop'
$word=$null; $doc=$null; $owned=$false
# Join only the private per-conversion job. Existing user Word instances are excluded.
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MSPJob {
 [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] public static extern IntPtr OpenJobObject(uint access, bool inherit, string name);
 [DllImport("kernel32.dll", SetLastError=true)] public static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
 [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr handle);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr window, out uint processId);
}
"@
function Join-PrivateJob($process) {
 $handle=[MSPJob]::OpenJobObject(1,$false,$env:MSP_DOCUMENT_JOB)
 if ($handle -eq [IntPtr]::Zero) { throw 'Private conversion job unavailable.' }
 try { if (-not [MSPJob]::AssignProcessToJobObject($handle,$process.Handle)) { throw 'Private conversion process could not be assigned.' } }
 finally { [void][MSPJob]::CloseHandle($handle) }
}
Join-PrivateJob ([System.Diagnostics.Process]::GetCurrentProcess())
$existingWord=@(Get-Process WINWORD -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)

try {
    if ($existingWord.Count -gt 0) { throw 'Close Microsoft Word before document conversion; existing sessions are preserved.' }
    $word=New-Object -ComObject Word.Application
    # New COM activation must create exactly one private Word process.
    # Refuse ambiguity before touching application properties or documents.
    $newWord=@(Get-Process WINWORD -ErrorAction SilentlyContinue | Where-Object { $existingWord -notcontains $_.Id })
    if ($newWord.Count -ne 1) { throw 'Could not identify a private Word process; conversion stopped.' }
    Join-PrivateJob $newWord[0]
    $probe=$word.Documents.Add()
    # Verify the COM object belongs to that process before setting app properties.
    [uint32]$wordProcessId=0
    [void][MSPJob]::GetWindowThreadProcessId([IntPtr]$probe.ActiveWindow.Hwnd,[ref]$wordProcessId)
    if ($wordProcessId -ne $newWord[0].Id -or $existingWord -contains $wordProcessId) {
        throw 'Could not establish exclusive ownership of Word; conversion stopped.'
    }
    $owned=$true
    $probe.Close(0); $probe=$null
    [Console]::Error.WriteLine('MSP_WORD_ATTACHED')
    $word.Visible=$false
    $word.AutomationSecurity=3
    $word.DisplayAlerts=0
    $doc=$word.Documents.Open($Source,$false,$true,$false)
    # Page statistics are undefined in the hidden window's web/draft layout.
    $doc.ActiveWindow.View.Type=3
    if ($Format -eq 17) { $doc.ExportAsFixedFormat($Output,17) }
    elseif ($Format -eq 7) { $doc.SaveAs2($Output,7,$false,'',$false,'',$false,$false,$false,$false,$false,65001) }
    else { $doc.SaveAs2($Output,$Format) }
    $doc.Repaginate()
    @{status='PASS';pages=$doc.ComputeStatistics(2);tables=$doc.Tables.Count;images=$doc.InlineShapes.Count;text=$doc.Content.Text} | ConvertTo-Json -Depth 3 -Compress | Write-Output
} catch { Write-Error $_; exit 1 }
finally { if ($owned) { if ($doc) {$doc.Close(0)}; if ($word) {$word.Quit()} } }
