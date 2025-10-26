# Plant Count Service - Windows Nginx Setup Script
# This script configures nginx on Windows to forward requests to WSL

param(
    [string]$NginxPath = "C:\nginx",
    [string]$WslIp = ""
)

$ErrorActionPreference = "Stop"

Write-Host "========================================"  -ForegroundColor Green
Write-Host "Plant Count Service - Windows Nginx Setup" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

# Step 1: Detect WSL IP if not provided
if ([string]::IsNullOrEmpty($WslIp)) {
    Write-Host "`n[1/6] Detecting WSL IP address..." -ForegroundColor Yellow
    try {
        $WslIp = wsl hostname -I | ForEach-Object { $_.Trim().Split()[0] }
        Write-Host "  WSL IP detected: $WslIp" -ForegroundColor Green
    }
    catch {
        Write-Host "  Error: Could not detect WSL IP automatically" -ForegroundColor Red
        $WslIp = Read-Host "Please enter WSL IP address manually"
    }
}
else {
    Write-Host "`n[1/6] Using provided WSL IP: $WslIp" -ForegroundColor Green
}

# Step 2: Check if nginx is installed
Write-Host "`n[2/6] Checking nginx installation..." -ForegroundColor Yellow
if (-not (Test-Path "$NginxPath\nginx.exe")) {
    Write-Host "  nginx not found at $NginxPath" -ForegroundColor Red
    Write-Host "  Please download nginx from: http://nginx.org/en/download.html" -ForegroundColor Yellow
    Write-Host "  Extract to: $NginxPath" -ForegroundColor Yellow
    exit 1
}
Write-Host "  nginx found at $NginxPath" -ForegroundColor Green

# Step 3: Stop nginx if running
Write-Host "`n[3/6] Stopping nginx if running..." -ForegroundColor Yellow
Push-Location $NginxPath
try {
    & .\nginx.exe -s stop 2>$null
    Start-Sleep -Seconds 2
    Write-Host "  nginx stopped" -ForegroundColor Green
}
catch {
    Write-Host "  nginx was not running" -ForegroundColor Yellow
}

# Step 4: Backup existing configuration
Write-Host "`n[4/6] Backing up existing configuration..." -ForegroundColor Yellow
$confPath = "$NginxPath\conf\nginx.conf"
if (Test-Path $confPath) {
    $backupPath = "$NginxPath\conf\nginx.conf.backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
    Copy-Item $confPath $backupPath
    Write-Host "  Backup created: $backupPath" -ForegroundColor Green
}

# Step 5: Create nginx configuration
Write-Host "`n[5/6] Creating nginx configuration..." -ForegroundColor Yellow
$nginxConfig = @"
worker_processes  1;

events {
    worker_connections  1024;
}

http {
    include       mime.types;
    default_type  application/octet-stream;

    sendfile        on;
    keepalive_timeout  65;

    # Plant Count Service - WSL Proxy
    server {
        listen       7677;
        server_name  localhost;

        # Increase timeouts for long-running requests
        proxy_connect_timeout 300s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
        send_timeout 300s;

        # Increase body size limit for training data
        client_max_body_size 100M;
        client_body_buffer_size 100M;

        location / {
            proxy_pass http://${WslIp}:7677;
            proxy_http_version 1.1;
            proxy_set_header Upgrade `$http_upgrade;
            proxy_set_header Connection 'upgrade';
            proxy_set_header Host `$host;
            proxy_cache_bypass `$http_upgrade;
            proxy_set_header X-Real-IP `$remote_addr;
            proxy_set_header X-Forwarded-For `$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto `$scheme;
        }
    }
}
"@

Set-Content -Path $confPath -Value $nginxConfig -Encoding UTF8
Write-Host "  Configuration created" -ForegroundColor Green

# Step 6: Start nginx
Write-Host "`n[6/6] Starting nginx..." -ForegroundColor Yellow
try {
    Start-Process -FilePath ".\nginx.exe" -WindowStyle Hidden
    Start-Sleep -Seconds 2
    
    # Verify nginx is running
    $nginxProcess = Get-Process nginx -ErrorAction SilentlyContinue
    if ($nginxProcess) {
        Write-Host "  nginx started successfully" -ForegroundColor Green
    }
    else {
        Write-Host "  Warning: Could not verify nginx process" -ForegroundColor Yellow
    }
}
catch {
    Write-Host "  Error starting nginx: $_" -ForegroundColor Red
    exit 1
}
finally {
    Pop-Location
}

# Get Windows IP
$WindowsIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -notlike "*Loopback*" -and $_.InterfaceAlias -notlike "*WSL*" }).IPAddress | Select-Object -First 1

Write-Host "`n========================================" -ForegroundColor Green
Write-Host "Nginx Setup Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Configuration Details:" -ForegroundColor Cyan
Write-Host "  Windows IP: $WindowsIp" -ForegroundColor White
Write-Host "  WSL IP: $WslIp" -ForegroundColor White
Write-Host "  Listen Port: 7677" -ForegroundColor White
Write-Host "  Proxy Target: http://${WslIp}:7677" -ForegroundColor White
Write-Host ""
Write-Host "Test the service:" -ForegroundColor Cyan
Write-Host "  From Windows: " -NoNewline -ForegroundColor White
Write-Host "curl http://localhost:7677" -ForegroundColor Yellow
Write-Host "  From network: " -NoNewline -ForegroundColor White
Write-Host "curl http://${WindowsIp}:7677" -ForegroundColor Yellow
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Configure router port forwarding:" -ForegroundColor White
Write-Host "     external_ip:7677 -> ${WindowsIp}:7677" -ForegroundColor Yellow
Write-Host "  2. Test external access:" -ForegroundColor White
Write-Host "     curl http://your_external_ip:7677" -ForegroundColor Yellow
Write-Host ""
Write-Host "Nginx commands:" -ForegroundColor Cyan
Write-Host "  Stop:    " -NoNewline -ForegroundColor White
Write-Host "cd $NginxPath; .\nginx.exe -s stop" -ForegroundColor Yellow
Write-Host "  Reload:  " -NoNewline -ForegroundColor White
Write-Host "cd $NginxPath; .\nginx.exe -s reload" -ForegroundColor Yellow
Write-Host "  Restart: " -NoNewline -ForegroundColor White
Write-Host "cd $NginxPath; .\nginx.exe -s stop; Start-Sleep 2; .\nginx.exe" -ForegroundColor Yellow
