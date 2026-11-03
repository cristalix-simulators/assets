param(
    [string]$ManifestPath = "$PSScriptRoot/prompts.json",
    [string]$OutputRoot = "$PSScriptRoot/../../storage/new-year/quest/v1"
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
public static class QuestSpriteBounds {
    public static Rectangle Find(Bitmap image) {
        int left = image.Width, top = image.Height, right = -1, bottom = -1;
        for (int y = 0; y < image.Height; y++) {
            for (int x = 0; x < image.Width; x++) {
                if (image.GetPixel(x, y).A >= 128) {
                    left = Math.Min(left, x); right = Math.Max(right, x);
                    top = Math.Min(top, y); bottom = Math.Max(bottom, y);
                }
            }
        }
        if (right < left) throw new InvalidOperationException("Empty generated icon");
        return new Rectangle(left, top, right - left + 1, bottom - top + 1);
    }
}
'@
$manifest = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$sourceFolder = Join-Path $PSScriptRoot 'sources'
New-Item -ItemType Directory -Path $sourceFolder -Force | Out-Null

foreach ($asset in $manifest.assets) {
    $archivedSource = Join-Path $sourceFolder "$($asset.name).png"
    $sourcePath = $asset.sourceFile
    if (Test-Path -LiteralPath $archivedSource) { $sourcePath = $archivedSource }
    if (-not $sourcePath -or -not (Test-Path -LiteralPath $sourcePath)) {
        throw "Missing generated source: $($asset.name)"
    }
    $folder = Join-Path $OutputRoot $asset.category
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    if ($sourcePath -ne $archivedSource) {
        Copy-Item -LiteralPath $sourcePath -Destination $archivedSource
    }
    $source = [System.Drawing.Bitmap]::FromFile($sourcePath)
    $output = New-Object System.Drawing.Bitmap([int]$asset.size, [int]$asset.size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($output)
    try {
        $graphics.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
        $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
        $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::Half
        $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::None
        $graphics.Clear([System.Drawing.Color]::Transparent)
        $sourceRect = New-Object System.Drawing.Rectangle(0, 0, $source.Width, $source.Height)
        $targetRect = New-Object System.Drawing.Rectangle(0, 0, [int]$asset.size, [int]$asset.size)
        if ($asset.category -eq 'icons') {
            $sourceRect = [QuestSpriteBounds]::Find($source)
            $width = $sourceRect.Width; $height = $sourceRect.Height
            $scale = 52.0 / [Math]::Max($width, $height)
            $targetWidth = [Math]::Max(1, [int][Math]::Round($width * $scale))
            $targetHeight = [Math]::Max(1, [int][Math]::Round($height * $scale))
            $targetRect = New-Object System.Drawing.Rectangle([int][Math]::Floor((64 - $targetWidth) / 2), [int][Math]::Floor((64 - $targetHeight) / 2), $targetWidth, $targetHeight)
        }
        $graphics.DrawImage($source, $targetRect, $sourceRect, [System.Drawing.GraphicsUnit]::Pixel)
        $output.Save((Join-Path $folder "$($asset.name).png"), [System.Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $graphics.Dispose(); $output.Dispose(); $source.Dispose()
    }
    Write-Output "Exported $($asset.category)/$($asset.name).png ($($asset.size)x$($asset.size))"
}
