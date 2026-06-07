$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$OutputDir = Join-Path $Root "reports\excel_tables"
$SourceDir = Join-Path $OutputDir "source_csv"

function Read-CsvRows($Path) {
    $rows = Import-Csv -LiteralPath $Path -Encoding UTF8
    if ($rows.Count -eq 0) {
        return @()
    }
    $headers = @($rows[0].PSObject.Properties.Name)
    $matrix = New-Object System.Collections.Generic.List[object]
    $matrix.Add($headers) | Out-Null
    foreach ($row in $rows) {
        $values = @()
        foreach ($header in $headers) {
            $values += [string]$row.$header
        }
        $matrix.Add($values) | Out-Null
    }
    return ,$matrix.ToArray()
}

function Set-CellValue($Worksheet, [int]$Row, [int]$Col, $Value) {
    $Worksheet.Cells.Item($Row, $Col).Value2 = [string]$Value
}

function Apply-TableStyle($Worksheet, [int]$HeaderRow, [int]$LastRow, [int]$LastCol, [int]$ResultCol) {
    $Worksheet.Activate() | Out-Null
    $Worksheet.Application.ActiveWindow.DisplayGridlines = $false

    $titleRange = $Worksheet.Range($Worksheet.Cells.Item(1, 1), $Worksheet.Cells.Item(1, $LastCol))
    $titleRange.Merge() | Out-Null
    $titleRange.Interior.Color = 3350551
    $titleRange.Font.Color = 16777215
    $titleRange.Font.Bold = $true
    $titleRange.Font.Size = 16
    $titleRange.HorizontalAlignment = -4108
    $titleRange.VerticalAlignment = -4108
    $titleRange.RowHeight = 30

    $metaRange = $Worksheet.Range($Worksheet.Cells.Item(2, 1), $Worksheet.Cells.Item(2, $LastCol))
    $metaRange.Interior.Color = 16774632
    $metaRange.Font.Color = 6908265

    $headerRange = $Worksheet.Range($Worksheet.Cells.Item($HeaderRow, 1), $Worksheet.Cells.Item($HeaderRow, $LastCol))
    $headerRange.Interior.Color = 7585583
    $headerRange.Font.Color = 16777215
    $headerRange.Font.Bold = $true
    $headerRange.HorizontalAlignment = -4108
    $headerRange.VerticalAlignment = -4108
    $headerRange.WrapText = $true

    $usedRange = $Worksheet.Range($Worksheet.Cells.Item(1, 1), $Worksheet.Cells.Item($LastRow, $LastCol))
    $usedRange.Font.Name = "Microsoft YaHei"
    $usedRange.Font.Size = 10
    $usedRange.Borders.LineStyle = 1
    $usedRange.Borders.Color = 14540253
    $usedRange.WrapText = $true
    $usedRange.VerticalAlignment = -4160

    if ($LastRow -gt $HeaderRow) {
        $bodyRange = $Worksheet.Range($Worksheet.Cells.Item($HeaderRow + 1, 1), $Worksheet.Cells.Item($LastRow, $LastCol))
        $bodyRange.RowHeight = 38
    }

    if ($ResultCol -gt 0) {
        for ($r = $HeaderRow + 1; $r -le $LastRow; $r++) {
            $cell = $Worksheet.Cells.Item($r, $ResultCol)
            $text = [string]$cell.Value2
            if ($text -eq "passed" -or $text -eq "pass") {
                $cell.Interior.Color = 15531233
                $cell.Font.Color = 4094797
                $cell.Font.Bold = $true
                $cell.HorizontalAlignment = -4108
            } elseif ($text -eq "failed" -or $text -eq "fail" -or $text -like "*failed*") {
                $cell.Interior.Color = 15395583
                $cell.Font.Color = 2304921
                $cell.Font.Bold = $true
                $cell.HorizontalAlignment = -4108
            }
        }
    }

    $filterRange = $Worksheet.Range($Worksheet.Cells.Item($HeaderRow, 1), $Worksheet.Cells.Item($LastRow, $LastCol))
    $filterRange.AutoFilter() | Out-Null
    $Worksheet.Application.ActiveWindow.SplitRow = $HeaderRow
    $Worksheet.Application.ActiveWindow.FreezePanes = $true
}

function Fill-Sheet($Worksheet, [string]$Title, $Rows, [int[]]$Widths, [int]$ResultCol) {
    $lastCol = $Rows[0].Count
    Set-CellValue $Worksheet 1 1 $Title
    Set-CellValue $Worksheet 2 1 ("Generated at: " + (Get-Date -Format "yyyy-MM-dd HH:mm:ss"))

    $startRow = 4
    for ($r = 0; $r -lt $Rows.Count; $r++) {
        $row = $Rows[$r]
        for ($c = 0; $c -lt $row.Count; $c++) {
            Set-CellValue $Worksheet ($startRow + $r) ($c + 1) $row[$c]
        }
    }

    for ($i = 0; $i -lt $Widths.Count; $i++) {
        $Worksheet.Columns.Item($i + 1).ColumnWidth = $Widths[$i]
    }
    Apply-TableStyle $Worksheet $startRow ($startRow + $Rows.Count - 1) $lastCol $ResultCol
}

function Save-Workbook($Workbook, [string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path -Force
    }
    $Workbook.SaveAs($Path, 51)
    $Workbook.Close($true)
}

python (Join-Path $Root "tools\build_excel_tables.py") | Out-Null

Get-ChildItem -LiteralPath $OutputDir -Filter "*.xlsx" | Remove-Item -Force

$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false

try {
    $allWorkbook = $excel.Workbooks.Add()
    while ($allWorkbook.Worksheets.Count -gt 1) {
        $allWorkbook.Worksheets.Item($allWorkbook.Worksheets.Count).Delete()
    }
    $sheet = $allWorkbook.Worksheets.Item(1)
    $sheet.Name = "All Cases"
    Fill-Sheet $sheet "ColorHub All Test Cases" (Read-CsvRows (Join-Path $SourceDir "all_cases.csv")) @(8, 12, 22, 34, 28, 24, 45, 12) 8
    Save-Workbook $allWorkbook (Join-Path $OutputDir "ColorHub_all_test_cases.xlsx")

    $moduleWorkbook = $excel.Workbooks.Add()
    while ($moduleWorkbook.Worksheets.Count -gt 1) {
        $moduleWorkbook.Worksheets.Item($moduleWorkbook.Worksheets.Count).Delete()
    }

    $moduleSpecs = @(
        @{ Name = "Summary"; Title = "ColorHub Module Result Summary"; File = "module_summary.csv"; Widths = @(18, 12, 12, 12, 14); ResultCol = 0 },
        @{ Name = "Home"; Title = "ColorHub Home Module Test Points"; File = "module_home.csv"; Widths = @(24, 36, 52, 46, 14); ResultCol = 5 },
        @{ Name = "Search"; Title = "ColorHub Search Module Test Points"; File = "module_search.csv"; Widths = @(24, 42, 52, 46, 14); ResultCol = 5 },
        @{ Name = "Detail"; Title = "ColorHub Detail Module Test Points"; File = "module_detail.csv"; Widths = @(24, 36, 52, 46, 14); ResultCol = 5 },
        @{ Name = "Nav"; Title = "ColorHub Navigation Module Test Points"; File = "module_nav.csv"; Widths = @(24, 36, 52, 46, 14); ResultCol = 5 },
        @{ Name = "Auth"; Title = "ColorHub Login Module Test Points"; File = "module_auth.csv"; Widths = @(24, 36, 52, 46, 14); ResultCol = 5 },
        @{ Name = "Register"; Title = "ColorHub Register Module Test Points"; File = "module_register.csv"; Widths = @(24, 36, 52, 46, 14); ResultCol = 5 },
        @{ Name = "Trace"; Title = "ColorHub Traceability Module Test Points"; File = "module_traceability.csv"; Widths = @(24, 36, 52, 46, 14); ResultCol = 5 }
    )

    for ($i = 0; $i -lt $moduleSpecs.Count; $i++) {
        if ($i -eq 0) {
            $ws = $moduleWorkbook.Worksheets.Item(1)
        } else {
            $ws = $moduleWorkbook.Worksheets.Add([System.Type]::Missing, $moduleWorkbook.Worksheets.Item($moduleWorkbook.Worksheets.Count))
        }
        $spec = $moduleSpecs[$i]
        $ws.Name = $spec.Name
        Fill-Sheet $ws $spec.Title (Read-CsvRows (Join-Path $SourceDir $spec.File)) $spec.Widths $spec.ResultCol
    }
    Save-Workbook $moduleWorkbook (Join-Path $OutputDir "ColorHub_module_test_points.xlsx")
}
finally {
    $excel.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($excel) | Out-Null
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}

Write-Host (Join-Path $OutputDir "ColorHub_all_test_cases.xlsx")
Write-Host (Join-Path $OutputDir "ColorHub_module_test_points.xlsx")
