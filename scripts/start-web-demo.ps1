<#
.SYNOPSIS
Opens the web app to the people who have the access code, for one session: Cloudflare quick tunnel + analysis server on this computer.

.DESCRIPTION
For the maintainer only, printed test pages only. See backend/README.md, "Test-access mode", and ADR 0010.
Ctrl+C, a failure or a closed window stops the tunnel first, then the server, and nothing else.

  powershell -ExecutionPolicy Bypass -File scripts\start-web-demo.ps1

.PARAMETER AskMails
Second lock: Cloudflare opens the page only for the e-mail addresses typed at the start, after a PIN sent by e-mail.
Without it, our access code is the only lock, and anybody who has the link sees the login page.
.PARAMETER Port
Local port of the server.
.PARAMETER Cloudflared
Path of cloudflared, if it is not in PATH or in Program Files.
.PARAMETER Replay
Folder of saved network outputs: test mode of the server, without the GPU.
.PARAMETER TimeoutSeconds
How long the server may take to load its network.
#>
param(
    [switch]$AskMails,
    [ValidateRange(1024, 65535)][int]$Port = 8000,
    [string]$Cloudflared,
    [string]$Replay,
    [int]$TimeoutSeconds = 600
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$repo = Split-Path -Parent $PSScriptRoot
$codeFile = Join-Path $repo 'secrets\access-code.txt'
$web = Join-Path $repo 'mobile\build\web'
$buildMark = 'ECG-AI KG - test pages only'  # BUILD_MARK in backend/ecg_server/access.py
$buildHelp = @"
Build it first (Flutter must be in PATH):
  cd "$repo\mobile"
  flutter build web --release --no-web-resources-cdn --dart-define=ECG_TEST_ACCESS=same-origin
"@

# Each program runs in its own Windows job. Stopping a job stops exactly that program and its children, and
# Windows does it too when this script dies (closed window). Own hidden console: Ctrl+C reaches only this script,
# so the order of the stop is ours.
if (-not ('EcgWebDemo.Child' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Concurrent;
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace EcgWebDemo {
    public sealed class Child {
        [StructLayout(LayoutKind.Sequential)]
        struct Limits {
            public long ProcessTime, JobTime;
            public uint Flags;
            public UIntPtr MinSet, MaxSet;
            public uint ActiveProcesses;
            public UIntPtr Affinity;
            public uint Priority, Scheduling;
            public ulong Io1, Io2, Io3, Io4, Io5, Io6;
            public UIntPtr ProcessMemory, JobMemory, PeakProcess, PeakJob;
        }
        [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)]
        static extern IntPtr CreateJobObject(IntPtr security, string name);
        [DllImport("kernel32", SetLastError = true)]
        static extern bool SetInformationJobObject(IntPtr job, int kind, ref Limits info, int size);
        [DllImport("kernel32", SetLastError = true)]
        static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
        [DllImport("kernel32", SetLastError = true)]
        static extern bool TerminateJobObject(IntPtr job, uint code);
        [DllImport("kernel32")]
        static extern bool CloseHandle(IntPtr handle);

        readonly Process process = new Process();
        readonly ConcurrentQueue<string> lines = new ConcurrentQueue<string>();
        IntPtr job;

        public Child(string file, string arguments, string folder, string[] remove, string[] set) {
            job = CreateJobObject(IntPtr.Zero, null);
            var limits = new Limits { Flags = 0x2000 };  // kill on job close
            if (job == IntPtr.Zero || !SetInformationJobObject(job, 9, ref limits, Marshal.SizeOf(limits)))
                throw new Win32Exception();
            var s = process.StartInfo;
            s.FileName = file;
            s.Arguments = arguments;
            s.WorkingDirectory = folder;
            s.UseShellExecute = false;
            s.CreateNoWindow = true;
            s.RedirectStandardInput = s.RedirectStandardOutput = s.RedirectStandardError = true;
            foreach (var name in remove) s.EnvironmentVariables.Remove(name);
            for (var i = 0; i + 1 < set.Length; i += 2) s.EnvironmentVariables[set[i]] = set[i + 1];
            process.OutputDataReceived += (o, e) => { if (e.Data != null) lines.Enqueue(e.Data); };
            process.ErrorDataReceived += (o, e) => { if (e.Data != null) lines.Enqueue(e.Data); };
            process.Start();
            if (!AssignProcessToJobObject(job, process.Handle) && !process.HasExited) {
                var error = new Win32Exception();
                process.Kill();
                throw error;
            }
            process.StandardInput.Close();
            process.BeginOutputReadLine();
            process.BeginErrorReadLine();
        }
        public int Id { get { return process.Id; } }
        public bool HasExited { get { return process.HasExited; } }
        public int ExitCode { get { return process.ExitCode; } }
        public string NextLine() { string s; return lines.TryDequeue(out s) ? s : null; }
        public bool Wait(int ms) {
            if (!process.WaitForExit(ms)) return false;
            process.WaitForExit();  // the rest of the output
            return true;
        }
        public bool Stop() {
            if (job == IntPtr.Zero) return true;
            TerminateJobObject(job, 1);
            var stopped = process.WaitForExit(10000);
            CloseHandle(job);
            job = IntPtr.Zero;
            return stopped;
        }
    }
}
'@
}

function Say([string]$text) { [Console]::WriteLine($text) }

$script:mails = @()
function Hide-Mail([string]$line) {
    foreach ($m in $script:mails) { $line = $line -replace [regex]::Escape($m), '[address]' }
    $line
}

function Start-Child([string]$file, [string[]]$arguments, [string[]]$set = @()) {
    # The access code goes to no child, and no TUNNEL_* setting of this computer may change the tunnel.
    $remove = @('ECG_ACCESS_CODE') + @(Get-ChildItem Env: | Where-Object { $_.Name -like 'TUNNEL_*' } | ForEach-Object { $_.Name })
    $quoted = $arguments | ForEach-Object { if ($_ -match '\s') { '"' + $_.TrimEnd('\') + '"' } else { $_ } }
    New-Object EcgWebDemo.Child -ArgumentList $file, ($quoted -join ' '), $repo, ([string[]]$remove), ([string[]]$set)
}

function Read-Lines($child) {
    while ($null -ne ($line = $child.NextLine())) { $line }
}

function Invoke-Child([string]$file, [string[]]$arguments, [int]$seconds) {
    $child = Start-Child $file $arguments
    try {
        if (-not $child.Wait($seconds * 1000)) { throw "$(Split-Path -Leaf $file) did not finish in $seconds s." }
        [pscustomobject]@{ Code = $child.ExitCode; Lines = @(Read-Lines $child) }
    } finally { [void]$child.Stop() }
}

function Find-Cloudflared {
    if ($Cloudflared) {
        if (-not (Test-Path -LiteralPath $Cloudflared -PathType Leaf)) { throw "No cloudflared at $Cloudflared" }
        return (Resolve-Path -LiteralPath $Cloudflared).ProviderPath
    }
    $found = @(Get-Command cloudflared -CommandType Application -ErrorAction SilentlyContinue)
    if ($found) { return $found[0].Path }
    foreach ($folder in $env:ProgramFiles, ${env:ProgramFiles(x86)}) {
        $file = "$folder\cloudflared\cloudflared.exe"
        if ($folder -and (Test-Path -LiteralPath $file)) { return $file }
    }
    throw 'cloudflared was not found. Install it yourself (see backend/README.md), then start again.'
}

function Assert-FreePort {
    $used = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if (-not $used) { return }
    $owner = $used[0].OwningProcess
    $process = Get-Process -Id $owner -ErrorAction SilentlyContinue
    $name = if ($process) { $process.ProcessName } else { 'unknown' }
    throw "Port $Port is used by $name (PID $owner). Stop it yourself if it is the usual server, or use -Port."
}

function Assert-WebBuild {
    $js = Join-Path $web 'main.dart.js'
    if (-not (Test-Path -LiteralPath $js) -or -not (Test-Path -LiteralPath (Join-Path $web 'index.html'))) {
        throw "There is no web build in $web.`n$buildHelp"
    }
    if (-not (Select-String -LiteralPath $js -SimpleMatch $buildMark -CaseSensitive -Quiet)) {
        throw "The web build was not made for the test-access mode.`n$buildHelp"
    }
    $built = (Get-Item -LiteralPath $js).LastWriteTime
    $newer = Get-ChildItem (Join-Path $repo 'mobile\lib') -Recurse -Filter *.dart -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -gt $built } | Select-Object -First 1
    if ($newer) { Say "WARNING: the app changed after this web build. To show the new version, stop and build again.`n$buildHelp" }
}

function Assert-NoConfig {
    # Only a tunnel with the e-mail check says which local address it serves. A configuration file could change it.
    foreach ($folder in '.cloudflared', '.cloudflare-warp', 'cloudflare-warp') {
        foreach ($file in 'config.yml', 'config.yaml') {
            $path = Join-Path $env:USERPROFILE "$folder\$file"
            if (Test-Path -LiteralPath $path) { throw "cloudflared would read $path, which can change what the link shows. Move that file away first." }
        }
    }
}

function Read-Mails {
    $text = Read-Host 'E-mail addresses that may open the link, separated by commas'
    $list = @("$text" -split '[,;\s]+' | Where-Object { $_ } | ForEach-Object { $_.ToLowerInvariant() } | Select-Object -Unique)
    if (-not $list) { throw 'No address given. The tunnel is never opened to everybody.' }
    foreach ($m in $list) {
        # Also keeps out wildcards (*@example.com) and anything that is not one plain argument.
        if ($m -notmatch '^[a-z0-9_%+][a-z0-9._%+-]*@([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$') {
            throw 'One of the addresses is not a plain e-mail address. Nothing was started.'
        }
    }
    $list
}

function Get-Status([string]$name) {
    # Status of the first page as the tunnel will ask for it: 401 is the login page.
    try {
        $r = [Net.WebRequest]::Create("http://127.0.0.1:$Port/")
        $r.Host = $name; $r.Proxy = $null; $r.Timeout = 5000; $r.AllowAutoRedirect = $false; $r.Accept = 'text/html'
        $answer = $r.GetResponse()
    } catch {
        $e = $_.Exception
        while ($e -and $e -isnot [Net.WebException]) { $e = $e.InnerException }
        if (-not $e -or -not $e.Response) { return 0 }
        $answer = $e.Response
    }
    $status = [int]$answer.StatusCode
    $answer.Close()
    $status
}

function Wait-Tunnel($tunnel, [int]$count) {
    # cloudflared prints a box about the tunnel. With addresses ($count > 0), every line of it is checked: the tunnel must
    # say itself that it asks for a code by e-mail, for this number of people and for this port. If not, it is closed.
    $seen = New-Object Collections.Generic.List[string]
    $name = $null; $protected = $false; $login = $false; $people = $false; $origin = $false
    $end = (Get-Date).AddSeconds(60)
    while ((Get-Date) -lt $end) {
        $gone = $tunnel.HasExited  # nothing more to read after this round
        foreach ($line in @(Read-Lines $tunnel)) {
            $seen.Add($line)
            if ($count -and $line -match 'Your quick Tunnel has been created') { throw 'cloudflared opened a tunnel WITHOUT the e-mail check. It is closed again.' }
            if ($line -match 'Your protected quick Tunnel has been created') { $protected = $true }
            if ($line -match '\|\s+https://([a-z0-9-]+\.trycloudflare\.com)/?\s+\|') { $name = $Matches[1]; if (-not $count) { return $name } }
            if ($line -match '\|\s+Authentication: One-Time PIN') { $login = $true }
            if ($line -match '\|\s+Allowed recipients: (.+?)\s+\|') { $people = $Matches[1] -match "^$count address(es)?$" }
            if ($line -match '\|\s+Local origin: (\S.*?)\s+\|') { $origin = $Matches[1].TrimEnd('/') -eq "http://127.0.0.1:$Port"; $gone = $true }  # the last line
        }
        if ($protected -and $name -and $login -and $people -and $origin) { return $name }
        if ($gone) { break }
        Start-Sleep -Milliseconds 200
    }
    $last = ($seen | Select-Object -Last 8 | ForEach-Object { '  ' + (Hide-Mail $_) }) -join "`n"
    if ($name) { throw "The tunnel did not confirm the e-mail check, the number of people and the port. It is closed again.`n$last" }
    throw "The tunnel did not start.`n$last"
}

function Wait-Server($server, $tunnel, [string]$name) {
    $seen = New-Object Collections.Generic.List[string]
    $loaded = $false
    $end = (Get-Date).AddSeconds($TimeoutSeconds)
    while ($true) {
        $why = $null
        if ($server.HasExited) { [void]$server.Wait(2000); $why = 'The server stopped.' }
        elseif ($tunnel.HasExited) { $why = 'The tunnel stopped.' }
        elseif ((Get-Date) -ge $end) { $why = "The server was not ready after $TimeoutSeconds s." }
        foreach ($line in @(Read-Lines $server)) {
            $seen.Add($line)
            if ($line -match 'network ready on') { $loaded = $true }
            if ($line -match 'network not available') { $why = 'The server could not load its network.' }
        }
        if ($why) { throw "$why`n" + (($seen | Select-Object -Last 8 | ForEach-Object { "  $_" }) -join "`n") }
        if ($loaded) {
            $status = Get-Status $name
            if ($status -eq 401) { return }
            if ($status -ne 0) { throw "The server answered $status instead of its login page." }
        }
        [void](Read-Lines $tunnel)
        Start-Sleep -Milliseconds 300
    }
}

$tunnel = $null; $server = $null; $exit = 1
try {
    $cf = Find-Cloudflared
    $help = Invoke-Child $cf @('tunnel', '--help') 30
    if ($AskMails -and -not ($help.Lines -match '--allowed-mail')) {
        throw "This cloudflared cannot limit a quick tunnel to e-mail addresses (--allowed-mail). Update it to 2026.9.2 or later: $cf"
    }
    $uv = @(Get-Command uv -CommandType Application -ErrorAction SilentlyContinue)
    if (-not $uv) { throw 'uv was not found in PATH.' }
    $uv = $uv[0].Path
    Assert-FreePort
    Assert-WebBuild
    if ($Replay) {
        if (-not (Test-Path -LiteralPath $Replay -PathType Container)) { throw "No folder $Replay" }
        $Replay = (Resolve-Path -LiteralPath $Replay).ProviderPath
    }
    if (-not (Test-Path -LiteralPath $codeFile)) {
        $made = Invoke-Child $uv @('run', '--project', 'backend', '--frozen', 'python', '-m', 'ecg_server.access') 300
        if ($made.Code -ne 0 -or -not (Test-Path -LiteralPath $codeFile)) { throw 'The access code could not be made. Try: uv run --project backend python -m ecg_server.access' }
        Say 'A new access code was made.'
    }

    if ($AskMails) { $script:mails = @(Read-Mails) } else { Assert-NoConfig }
    Say 'Opening the tunnel ...'
    $arguments = @('tunnel', '--no-autoupdate', '--loglevel', 'info', '--url', "http://127.0.0.1:$Port")
    foreach ($m in $script:mails) { $arguments += '--allowed-mail', $m }
    $tunnel = Start-Child $cf $arguments
    $name = Wait-Tunnel $tunnel $script:mails.Count

    Say 'Starting the server, this can take a minute ...'
    $arguments = @('run', '--project', 'backend', '--frozen', 'ecg-server', '--public-host', $name)
    if ($Replay) { $arguments += '--replay', $Replay }
    $server = Start-Child $uv $arguments @('ECG_SERVER_PORT', "$Port", 'ECG_START_TIMEOUT', "$TimeoutSeconds")
    Wait-Server $server $tunnel $name

    Say ''
    Say "  Link:         https://$name/"
    Say "  Access code:  in the file $codeFile"
    if ($AskMails) { Say "  People:       $($script:mails.Count) e-mail address(es). Cloudflare first asks for the address and sends a PIN to it." }
    else { Say '  People:       everybody who has the link AND the access code' }
    Say ''
    Say '  PRINTED TEST PAGES ONLY. No real patient ECG.'
    Say '  Send the code by another way than the link.'
    Say '  The link can need a minute to work. Ctrl+C closes everything.'
    Say ''
    while ($true) {
        foreach ($line in @(Read-Lines $server)) { Say "server: $line" }
        foreach ($line in @(Read-Lines $tunnel)) { if ($line -match ' (ERR|FTL) ') { Say "tunnel: $(Hide-Mail $line)" } }
        if ($tunnel.HasExited) { throw 'The tunnel stopped. The link does not work any more.' }
        if ($server.HasExited) { throw 'The server stopped.' }
        Start-Sleep -Milliseconds 300
    }
} catch {
    Say ''
    Say "STOPPED: $(Hide-Mail $_.Exception.Message)"
} finally {
    # Also runs on Ctrl+C. The tunnel first: nobody may reach a server that is going away, or its port later.
    foreach ($pair in @(@('tunnel', $tunnel), @('server', $server))) {
        if ($null -ne $pair[1]) {
            if ($pair[1].Stop()) { Say "Closed: $($pair[0])" } else { Say "WARNING: the $($pair[0]) (PID $($pair[1].Id)) is still closing. Check it in the Task Manager." }
        }
    }
}
exit $exit
