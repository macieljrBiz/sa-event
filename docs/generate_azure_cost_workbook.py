from copy import copy
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


OUTPUT = Path(__file__).with_name("azure-cost-estimate.xlsx")

NAVY = "17324D"
TEAL = "0E7490"
LIGHT_TEAL = "D9F0F3"
LIGHT_BLUE = "DCE6F1"
LIGHT_YELLOW = "FFF2CC"
WHITE = "FFFFFF"
BLACK = "000000"
BLUE = "0000FF"
GREEN = "008000"
GRAY = "64748B"
LIGHT_GRAY = "E2E8F0"

CURRENCY = '$#,##0.00;($#,##0.00);-'
NUMBER = '#,##0.00;(#,##0.00);-'
INTEGER = '#,##0;(#,##0);-'
PERCENT = '0.0%;(0.0%);-'

SOURCE_DATE = "2026-07-29"
RETAIL_API = "https://prices.azure.com/api/retail/prices"


def title(sheet, text, subtitle, end_column):
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=end_column)
    sheet["A1"] = text
    sheet["A1"].font = Font(name="Arial", size=20, bold=True, color=WHITE)
    sheet["A1"].fill = PatternFill("solid", fgColor=NAVY)
    sheet["A1"].alignment = Alignment(vertical="center")
    sheet.row_dimensions[1].height = 32
    sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=end_column)
    sheet["A2"] = subtitle
    sheet["A2"].font = Font(name="Arial", size=10, color=GRAY)
    sheet.row_dimensions[2].height = 24


def header(row):
    for cell in row:
        cell.font = Font(name="Arial", bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=TEAL)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def style_table(sheet, start_row, end_row, end_column):
    thin = Side(style="thin", color=LIGHT_GRAY)
    for row in sheet.iter_rows(min_row=start_row, max_row=end_row, min_col=1, max_col=end_column):
        for cell in row:
            font = copy(cell.font)
            font.name = "Arial"
            cell.font = font
            cell.border = Border(bottom=thin)
            cell.alignment = Alignment(vertical="top", wrap_text=True)


def define_name(workbook, sheet, name, reference):
    workbook.defined_names.add(DefinedName(name, attr_text=f"'{sheet.title}'!{reference}"))


def add_named_value(workbook, sheet, row, name):
    define_name(workbook, sheet, name, f"$C${row}")


def add_input(sheet, workbook, row, category, label, value, unit, name, note, attention=False):
    sheet.cell(row, 1, category)
    sheet.cell(row, 2, label)
    value_cell = sheet.cell(row, 3, value)
    value_cell.font = Font(name="Arial", color=BLUE)
    if attention:
        value_cell.fill = PatternFill("solid", fgColor=LIGHT_YELLOW)
    sheet.cell(row, 4, unit)
    sheet.cell(row, 5, note)
    add_named_value(workbook, sheet, row, name)


def build_workbook():
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    inputs = workbook.create_sheet("Inputs")
    model = workbook.create_sheet("Cost Model")
    rates = workbook.create_sheet("Rates")
    architecture = workbook.create_sheet("Architecture")

    for sheet in workbook.worksheets:
        sheet.sheet_view.showGridLines = False
        sheet.freeze_panes = "A4"

    title(inputs, "Azure Cost Inputs", "Blue cells are editable assumptions. Yellow cells require workload confirmation.", 5)
    inputs.append([])
    inputs.append(["Category", "Variable", "Value", "Unit", "Definition / guidance"])
    header(inputs[4])

    input_rows = [
        ("General", "Azure region", "Brazil South", "text", "Region", "Rates are validated for brazilsouth; update Rates when changing region.", False),
        ("General", "Currency", "USD", "text", "Currency", "Azure Retail Prices currency.", False),
        ("General", "Days per month", 30.4375, "days", "DaysPerMonth", "365.25 / 12 for recurring daily rates.", False),
        ("Traffic", "ZIP uploads per month", 10000, "uploads", "UploadsPerMonth", "POST /upload calls.", True),
        ("Traffic", "Average compressed ZIP size", 10, "MB/upload", "CompressedMBPerUpload", "Inbound data; Azure internet ingress is free.", True),
        ("Traffic", "Average extracted payload", 25, "MB/upload", "ExtractedMBPerUpload", "Total uncompressed files written to Blob Storage.", True),
        ("Traffic", "Average files per ZIP", 10, "files/upload", "FilesPerUpload", "Each file creates one blob write operation.", True),
        ("Traffic", "HTTP requests per upload", 3, "requests/upload", "RequestsPerUpload", "Upload, internal callback, and one file-list query.", True),
        ("Traffic", "Blob list operations per upload", 2, "operations/upload", "ListOpsPerUpload", "Callback listing plus one direct GET /files call.", True),
        ("Traffic", "Blob read operations per upload", 0, "operations/upload", "ReadOpsPerUpload", "Current application lists names but does not download blobs.", False),
        ("Traffic", "Internet response egress", 0.02, "MB/upload", "EgressMBPerUpload", "JSON responses only; upload ingress is not egress.", True),
        ("Storage", "Blob retention", 3, "months", "BlobRetentionMonths", "Steady-state retained payload; requires lifecycle deletion to enforce.", True),
        ("Compute", "Processor active duration", 2, "seconds/upload", "ProcessorSecondsPerUpload", "ZIP extraction and sequential blob uploads.", True),
        ("Compute", "Processor vCPU", 0.5, "vCPU/replica", "ProcessorVCPU", "Container Apps allocation during processing.", True),
        ("Compute", "Processor memory", 1, "GiB/replica", "ProcessorMemoryGiB", "Must cover compressed and extracted working set.", True),
        ("Compute", "Processor minimum replicas", 0, "replicas", "ProcessorMinReplicas", "Set to 1+ to avoid cold starts; adds idle cost.", False),
        ("Compute", "API active duration", 1, "seconds/upload", "ApiSecondsPerUpload", "Callback and file-list handling.", True),
        ("Compute", "API vCPU", 0.25, "vCPU/replica", "ApiVCPU", "Container Apps allocation during requests.", False),
        ("Compute", "API memory", 0.5, "GiB/replica", "ApiMemoryGiB", "Container Apps allocation during requests.", False),
        ("Compute", "API minimum replicas", 0, "replicas", "ApiMinReplicas", "Set to 1+ for always-ready API; adds idle cost.", False),
        ("Registry", "Container images stored", 1, "GB", "RegistryStorageGB", "Total unique layers retained in ACR.", False),
        ("Observability", "Logs ingested", 10, "GB/month", "LogsIngestedGB", "Container stdout/stderr and platform logs.", True),
        ("Observability", "Interactive log retention", 30, "days", "LogRetentionDays", "31 days included for Analytics Logs in this model.", False),
        ("Reliability", "Monthly cost contingency", 15 / 100, "%", "ContingencyPct", "Covers rate drift and unmodeled low-volume operations.", False),
    ]
    for offset, values in enumerate(input_rows, start=5):
        add_input(inputs, workbook, offset, *values)
    inputs.auto_filter.ref = f"A4:E{4 + len(input_rows)}"
    inputs.column_dimensions["A"].width = 18
    inputs.column_dimensions["B"].width = 34
    inputs.column_dimensions["C"].width = 18
    inputs.column_dimensions["D"].width = 20
    inputs.column_dimensions["E"].width = 66
    for row in range(5, 5 + len(input_rows)):
        inputs.cell(row, 3).number_format = PERCENT if inputs.cell(row, 4).value == "%" else NUMBER
    style_table(inputs, 5, 4 + len(input_rows), 5)

    title(rates, "Validated Azure Retail Rates", f"Pay-as-you-go USD rates retrieved {SOURCE_DATE}; editable blue hardcodes support regional updates.", 8)
    rates.append([])
    rates.append(["Service", "Meter", "SKU / product", "Rate", "Unit", "Included grant", "Effective date", "Source"])
    header(rates[4])
    rate_rows = [
        ("Container Apps", "vCPU Active Usage", "Standard consumption", 0.000024, "vCPU-second", 180000, "2022-06-01", RETAIL_API, "RateCAVCPUActive", "FreeVCPUSeconds"),
        ("Container Apps", "Memory Active Usage", "Standard consumption", 0.000003, "GiB-second", 360000, "2022-06-01", RETAIL_API, "RateCAMemoryActive", "FreeMemoryGiBSeconds"),
        ("Container Apps", "vCPU Idle Usage", "Standard consumption", 0.000003, "vCPU-second", 0, "2022-06-01", RETAIL_API, "RateCAVCPUIdle", None),
        ("Container Apps", "Memory Idle Usage", "Standard consumption", 0.000003, "GiB-second", 0, "2022-06-01", RETAIL_API, "RateCAMemoryIdle", None),
        ("Container Apps", "Requests", "Standard consumption", 0.4, "1M requests", 2000000, "2022-06-01", RETAIL_API, "RateCARequestsPerMillion", "FreeRequests"),
        ("Blob Storage", "Hot LRS Data Stored", "Blob Storage", 0.0326, "GB/month", 0, "2018-04-27", RETAIL_API, "RateBlobCapacity", None),
        ("Blob Storage", "Hot LRS Write Operations", "Blob Storage", 0.07, "10K operations", 0, "2016-11-01", RETAIL_API, "RateBlobWritesPer10K", None),
        ("Blob Storage", "Hot Read Operations", "Blob Storage", 0.0056, "10K operations", 0, "2016-11-01", RETAIL_API, "RateBlobReadsPer10K", None),
        ("Blob Storage", "LRS List/Create Container Operations", "Blob Storage", 0.07, "10K operations", 0, "2018-12-01", RETAIL_API, "RateBlobListsPer10K", None),
        ("Container Registry", "Basic Registry Unit", "Basic", 0.1666, "day", 0, "2018-01-01", RETAIL_API, "RateACRBasicPerDay", None),
        ("Container Registry", "Data Stored", "Basic", 0.1, "GB/month", 10, "2018-02-20", RETAIL_API, "RateACRStorage", "FreeACRStorageGB"),
        ("Log Analytics", "Analytics Logs Data Ingestion", "Analytics Logs", 4.6, "GB", 5, "2018-02-01", RETAIL_API, "RateLogIngestion", "FreeLogIngestionGB"),
        ("Log Analytics", "Analytics Logs Data Retention", "Analytics Logs", 0.2, "GB/month", 31, "2018-02-01", RETAIL_API, "RateLogRetention", "IncludedLogRetentionDays"),
        ("Bandwidth", "Standard Data Transfer Out tier 1", "Routing Preference: MGN", 0.181, "GB", 100, "2022-05-01", RETAIL_API, "RateEgressTier1", "FreeEgressGB"),
        ("Bandwidth", "Standard Data Transfer Out tier 2", "Routing Preference: MGN", 0.17, "GB", 10335, "2022-05-01", RETAIL_API, "RateEgressTier2", "EgressTier2StartGB"),
        ("Bandwidth", "Standard Data Transfer Out tier 3", "Routing Preference: MGN", 0.175, "GB", 51295, "2022-05-01", RETAIL_API, "RateEgressTier3", "EgressTier3StartGB"),
        ("Bandwidth", "Standard Data Transfer Out tier 4", "Routing Preference: MGN", 0.16, "GB", 153695, "2022-05-01", RETAIL_API, "RateEgressTier4", "EgressTier4StartGB"),
        ("Bandwidth", "Standard Data Transfer Out tier 5", "Routing Preference: MGN", 0.16, "GB", 512095, "2022-05-01", RETAIL_API, "RateEgressTier5", "EgressTier5StartGB"),
    ]
    for row_index, values in enumerate(rate_rows, start=5):
        service, meter, sku, rate, unit, grant, effective, source, rate_name, grant_name = values
        rates.append([service, meter, sku, rate, unit, grant, effective, source])
        rates.cell(row_index, 4).font = Font(name="Arial", color=BLUE)
        rates.cell(row_index, 6).font = Font(name="Arial", color=BLUE)
        rates.cell(row_index, 4).number_format = '$0.000000'
        rates.cell(row_index, 6).number_format = INTEGER
        rates.cell(row_index, 8).hyperlink = source
        rates.cell(row_index, 8).style = "Hyperlink"
        define_name(workbook, rates, rate_name, f"$D${row_index}")
        if grant_name:
            define_name(workbook, rates, grant_name, f"$F${row_index}")
        rates.cell(row_index, 4).comment = Comment(
            f"Source: Azure Retail Prices API, {SOURCE_DATE}, {service} / {meter}, {source}",
            "GitHub Copilot",
        )
    rates.auto_filter.ref = f"A4:H{4 + len(rate_rows)}"
    widths = [20, 38, 30, 15, 18, 18, 16, 45]
    for index, width in enumerate(widths, start=1):
        rates.column_dimensions[get_column_letter(index)].width = width
    style_table(rates, 5, 4 + len(rate_rows), 8)

    title(model, "Monthly Cost Model", "Base cost is fixed or always-on; variable cost scales with editable workload assumptions.", 10)
    model.append([])
    model.append(["Class", "Azure resource", "Meter / component", "Quantity", "Unit", "Rate (USD)", "Base cost", "Variable cost", "Monthly total", "Cost driver"])
    header(model[4])
    model_rows = [
        ("Core", "Container Apps environment", "Consumption environment", "=0", "environment", "=0", "=0", "=0", "=G5+H5", "No environment base charge"),
        ("Core", "Container App: processor", "Active vCPU", "=UploadsPerMonth*ProcessorSecondsPerUpload*ProcessorVCPU", "vCPU-seconds", "=RateCAVCPUActive", "=0", "=MAX(D6-FreeVCPUSeconds,0)*F6", "=G6+H6", "Uploads, duration, allocated vCPU"),
        ("Core", "Container App: processor", "Active memory", "=UploadsPerMonth*ProcessorSecondsPerUpload*ProcessorMemoryGiB", "GiB-seconds", "=RateCAMemoryActive", "=0", "=MAX(D7-FreeMemoryGiBSeconds,0)*F7", "=G7+H7", "Uploads, duration, allocated memory"),
        ("Core", "Container App: API", "Active vCPU", "=UploadsPerMonth*ApiSecondsPerUpload*ApiVCPU", "vCPU-seconds", "=RateCAVCPUActive", "=0", "=(MAX(D6+D8-FreeVCPUSeconds,0)-MAX(D6-FreeVCPUSeconds,0))*F8", "=G8+H8", "Uploads, API duration, allocated vCPU"),
        ("Core", "Container App: API", "Active memory", "=UploadsPerMonth*ApiSecondsPerUpload*ApiMemoryGiB", "GiB-seconds", "=RateCAMemoryActive", "=0", "=(MAX(D7+D9-FreeMemoryGiBSeconds,0)-MAX(D7-FreeMemoryGiBSeconds,0))*F9", "=G9+H9", "Uploads, API duration, allocated memory"),
        ("Core", "Container Apps", "Idle vCPU for minimum replicas", "=(ProcessorMinReplicas*ProcessorVCPU+ApiMinReplicas*ApiVCPU)*DaysPerMonth*86400", "vCPU-seconds", "=RateCAVCPUIdle", "=D10*F10", "=0", "=G10+H10", "Minimum replicas and allocations"),
        ("Core", "Container Apps", "Idle memory for minimum replicas", "=(ProcessorMinReplicas*ProcessorMemoryGiB+ApiMinReplicas*ApiMemoryGiB)*DaysPerMonth*86400", "GiB-seconds", "=RateCAMemoryIdle", "=D11*F11", "=0", "=G11+H11", "Minimum replicas and allocations"),
        ("Core", "Container Apps", "HTTP requests", "=UploadsPerMonth*RequestsPerUpload", "requests", "=RateCARequestsPerMillion/1000000", "=0", "=MAX(D12-FreeRequests,0)*F12", "=G12+H12", "Requests per upload"),
        ("Core", "Storage account", "General-purpose v2 / Standard LRS", "=0", "account", "=0", "=0", "=0", "=G13+H13", "No account base charge"),
        ("Core", "Blob container: uploads", "Hot LRS capacity", "=UploadsPerMonth*ExtractedMBPerUpload/1024*BlobRetentionMonths", "GB-month", "=RateBlobCapacity", "=0", "=D14*F14", "=G14+H14", "Uploads, extracted size, retention"),
        ("Core", "Blob container: uploads", "Write operations", "=UploadsPerMonth*FilesPerUpload", "operations", "=RateBlobWritesPer10K/10000", "=0", "=D15*F15", "=G15+H15", "Files per ZIP"),
        ("Core", "Blob container: uploads", "List operations", "=UploadsPerMonth*ListOpsPerUpload", "operations", "=RateBlobListsPer10K/10000", "=0", "=D16*F16", "=G16+H16", "Callback and list API usage"),
        ("Core", "Blob container: uploads", "Read operations", "=UploadsPerMonth*ReadOpsPerUpload", "operations", "=RateBlobReadsPer10K/10000", "=0", "=D17*F17", "=G17+H17", "Future blob downloads"),
        ("Core", "Container Registry", "Basic registry", "=DaysPerMonth", "days", "=RateACRBasicPerDay", "=D18*F18", "=0", "=G18+H18", "One registry"),
        ("Core", "Container Registry", "Storage above included allowance", "=MAX(RegistryStorageGB-FreeACRStorageGB,0)", "GB-month", "=RateACRStorage", "=0", "=D19*F19", "=G19+H19", "Image layers retained"),
        ("Recommended", "Log Analytics workspace", "Workspace", "=0", "workspace", "=0", "=0", "=0", "=G20+H20", "No workspace base charge"),
        ("Recommended", "Log Analytics workspace", "Analytics Logs ingestion", "=MAX(LogsIngestedGB-FreeLogIngestionGB,0)", "GB", "=RateLogIngestion", "=0", "=D21*F21", "=G21+H21", "Logs ingested after free allowance"),
        ("Recommended", "Log Analytics workspace", "Retention above included period", "=IF(LogRetentionDays>IncludedLogRetentionDays,LogsIngestedGB*(LogRetentionDays-IncludedLogRetentionDays)/30,0)", "GB-month", "=RateLogRetention", "=0", "=D22*F22", "=G22+H22", "Log volume and retention days"),
        ("Recommended", "Application Insights", "Workspace-based telemetry", "=0", "resource", "=0", "=0", "=0", "=G23+H23", "Telemetry billed through Log Analytics"),
        ("Core", "Bandwidth", "Internet data ingress", "=UploadsPerMonth*CompressedMBPerUpload/1024", "GB", "=0", "=0", "=0", "=G24+H24", "Uploads; inbound transfer is free"),
        ("Core", "Bandwidth", "Internet data egress", "=UploadsPerMonth*EgressMBPerUpload/1024", "GB", "=RateEgressTier1", "=0", "=MAX(MIN(D25,EgressTier2StartGB)-FreeEgressGB,0)*RateEgressTier1+MAX(MIN(D25,EgressTier3StartGB)-EgressTier2StartGB,0)*RateEgressTier2+MAX(MIN(D25,EgressTier4StartGB)-EgressTier3StartGB,0)*RateEgressTier3+MAX(MIN(D25,EgressTier5StartGB)-EgressTier4StartGB,0)*RateEgressTier4+MAX(D25-EgressTier5StartGB,0)*RateEgressTier5", "=G25+H25", "Response payload to internet"),
        ("Core", "Managed identities and RBAC", "System-assigned identities / role assignments", "=2", "identities", "=0", "=0", "=0", "=G26+H26", "No direct service charge"),
    ]
    for row in model_rows:
        model.append(row)
    total_row = 5 + len(model_rows)
    model.cell(total_row, 1, "TOTAL BEFORE CONTINGENCY")
    model.cell(total_row, 7, f"=SUM(G5:G{total_row - 1})")
    model.cell(total_row, 8, f"=SUM(H5:H{total_row - 1})")
    model.cell(total_row, 9, f"=SUM(I5:I{total_row - 1})")
    contingency_row = total_row + 1
    model.cell(contingency_row, 1, "CONTINGENCY")
    model.cell(contingency_row, 9, f"=H{total_row}*ContingencyPct")
    grand_total_row = total_row + 2
    model.cell(grand_total_row, 1, "ESTIMATED MONTHLY TOTAL")
    model.cell(grand_total_row, 7, f"=G{total_row}")
    model.cell(grand_total_row, 8, f"=H{total_row}+I{contingency_row}")
    model.cell(grand_total_row, 9, f"=I{total_row}+I{contingency_row}")
    define_name(workbook, model, "MonthlyBaseCost", f"$G${grand_total_row}")
    define_name(workbook, model, "MonthlyVariableCost", f"$H${grand_total_row}")
    define_name(workbook, model, "MonthlyTotalCost", f"$I${grand_total_row}")
    model.auto_filter.ref = f"A4:J{total_row - 1}"
    model.freeze_panes = "A5"
    model.column_dimensions["A"].width = 16
    model.column_dimensions["B"].width = 30
    model.column_dimensions["C"].width = 36
    model.column_dimensions["D"].width = 18
    model.column_dimensions["E"].width = 18
    model.column_dimensions["F"].width = 15
    model.column_dimensions["G"].width = 16
    model.column_dimensions["H"].width = 16
    model.column_dimensions["I"].width = 16
    model.column_dimensions["J"].width = 40
    style_table(model, 5, grand_total_row, 10)
    for row in range(5, grand_total_row + 1):
        model.cell(row, 4).number_format = NUMBER
        for column in range(6, 10):
            model.cell(row, column).number_format = CURRENCY
    for row in (total_row, contingency_row, grand_total_row):
        for cell in model[row]:
            cell.font = Font(name="Arial", bold=True, color=BLACK)
            cell.fill = PatternFill("solid", fgColor=LIGHT_TEAL if row != grand_total_row else LIGHT_YELLOW)

    title(summary, "Azure Monthly Cost Estimate", "Scale-to-zero baseline for the ZIP Processor solution in Brazil South.", 8)
    summary["A4"] = "Estimate overview"
    summary["A4"].font = Font(name="Arial", size=14, bold=True, color=NAVY)
    summary["A6"] = "Base cost"
    summary["B6"] = "=MonthlyBaseCost"
    summary["A7"] = "Variable cost + contingency"
    summary["B7"] = "=MonthlyVariableCost"
    summary["A8"] = "Estimated monthly total"
    summary["B8"] = "=MonthlyTotalCost"
    summary["A9"] = "Estimated annual total"
    summary["B9"] = "=MonthlyTotalCost*12"
    for row in range(6, 10):
        summary.cell(row, 2).number_format = CURRENCY
        summary.cell(row, 2).font = Font(name="Arial", size=13, bold=row >= 8, color=GREEN)
    summary["A11"] = "Base scenario"
    summary["A11"].font = Font(name="Arial", size=14, bold=True, color=NAVY)
    summary_rows = [
        (12, "Region", "=Region"),
        (13, "Uploads / month", "=UploadsPerMonth"),
        (14, "Files / upload", "=FilesPerUpload"),
        (15, "Extracted MB / upload", "=ExtractedMBPerUpload"),
        (16, "Blob retention (months)", "=BlobRetentionMonths"),
        (17, "Minimum replicas", "=ProcessorMinReplicas+ApiMinReplicas"),
        (18, "Logs ingested (GB/month)", "=LogsIngestedGB"),
    ]
    for row, label, formula in summary_rows:
        summary.cell(row, 1, label)
        summary.cell(row, 2, formula)
        summary.cell(row, 2).font = Font(name="Arial", color=GREEN)
    summary["A20"] = "Interpretation"
    summary["A20"].font = Font(name="Arial", size=14, bold=True, color=NAVY)
    summary["A21"] = "The fixed baseline is primarily Azure Container Registry Basic. Container Apps can scale to zero; workload cost rises with processing duration and configured minimum replicas. Log ingestion can dominate small workloads, so measure and tune logging after deployment."
    summary.merge_cells("A21:H23")
    summary["A21"].alignment = Alignment(vertical="top", wrap_text=True)
    summary["A25"] = "Scope note"
    summary["A25"].font = Font(name="Arial", size=14, bold=True, color=NAVY)
    summary["A26"] = "Estimate excludes taxes, negotiated discounts, support plans, private networking, WAF/API Management, backup, disaster recovery, and engineering labor. Rates are public retail prices, not an Azure Cost Management forecast for an existing subscription."
    summary.merge_cells("A26:H28")
    summary["A26"].alignment = Alignment(vertical="top", wrap_text=True)
    summary.column_dimensions["A"].width = 34
    summary.column_dimensions["B"].width = 20
    for column in range(3, 9):
        summary.column_dimensions[get_column_letter(column)].width = 14

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Monthly Cost by Resource Meter"
    chart.y_axis.title = "USD / month"
    chart.height = 8
    chart.width = 16
    chart.add_data(Reference(model, min_col=9, min_row=4, max_row=total_row - 1), titles_from_data=True)
    chart.set_categories(Reference(model, min_col=2, min_row=5, max_row=total_row - 1))
    summary.add_chart(chart, "D5")

    title(architecture, "Azure Resource Inventory", "Minimal resource set mapped directly from the working Docker Compose topology.", 7)
    architecture.append([])
    architecture.append(["Priority", "Azure resource", "Count", "SKU / configuration", "Purpose", "Cost behavior", "Notes"])
    header(architecture[4])
    resource_rows = [
        ("Required", "Azure Container Apps environment", 1, "Consumption workload profile", "Hosts both FastAPI applications", "No base environment charge", "Keep both apps in one region/environment for internal DNS and traffic."),
        ("Required", "Container App: processor", 1, "0.5 vCPU / 1 GiB, min 0", "Receives ZIP, extracts, uploads blobs", "Active and optional idle compute + requests", "Public ingress; temporary files use ephemeral container storage."),
        ("Required", "Container App: API", 1, "0.25 vCPU / 0.5 GiB, min 0", "Callback and file listing", "Active and optional idle compute + requests", "Internal ingress is sufficient unless /files must be public."),
        ("Required", "Storage account", 1, "GPv2, Standard LRS, Hot", "Persistent extracted files", "Capacity and transactions", "Use lifecycle management to enforce the retention assumption."),
        ("Required", "Blob container", 1, "Private container", "Stores {uuid}/ file paths", "Included in storage account charges", "Use managed identity with Storage Blob Data Contributor."),
        ("Required", "Azure Container Registry", 1, "Basic", "Stores deployable container image", "Fixed daily registry + excess storage", "Both apps may share one image with different startup commands."),
        ("Required", "Managed identities / RBAC", 2, "System-assigned", "Passwordless access to Blob and ACR", "No direct charge", "Replace storage account connection strings in production."),
        ("Recommended", "Log Analytics workspace", 1, "Pay-as-you-go", "Container and platform logs", "Ingestion and excess retention", "Apply daily cap/transformations after measuring signal quality."),
        ("Recommended", "Application Insights", 1, "Workspace-based", "Requests, dependencies, failures", "Telemetry billed via Log Analytics", "Requires application instrumentation; not present in current code."),
        ("Optional", "Key Vault", 1, "Standard", "Secrets if any remain", "Operations-based", "Not required when all access uses managed identity."),
        ("Optional", "Front Door / WAF or API Management", 0, "Select after security review", "Edge protection and API governance", "Base + traffic charges", "Excluded because exposure, SLA, and policy requirements are unknown."),
    ]
    for row in resource_rows:
        architecture.append(row)
    architecture.auto_filter.ref = f"A4:G{4 + len(resource_rows)}"
    arch_widths = [16, 34, 10, 32, 38, 32, 62]
    for index, width in enumerate(arch_widths, start=1):
        architecture.column_dimensions[get_column_letter(index)].width = width
    style_table(architecture, 5, 4 + len(resource_rows), 7)

    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.font.name != "Arial":
                    font = copy(cell.font)
                    font.name = "Arial"
                    cell.font = font
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.outlinePr.summaryBelow = True

    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    workbook.calculation.calcMode = "auto"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT)


if __name__ == "__main__":
    build_workbook()
    print(OUTPUT)