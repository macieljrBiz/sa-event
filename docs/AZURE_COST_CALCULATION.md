# Azure cost calculation

## Purpose

This document describes the Azure resources and calculation model in [azure-cost-estimate.xlsx](azure-cost-estimate.xlsx). The workbook is a configurable planning estimate for this repository, not an invoice or an Azure Cost Management forecast based on deployed-resource history.

Pricing was retrieved on **2026-07-29** from the [Azure Retail Prices API](https://prices.azure.com/api/retail/prices). The baseline uses public pay-as-you-go prices in USD for **Brazil South**. Actual charges can differ due to enterprise agreements, taxes, currency conversion, free grants already consumed by other workloads, pricing changes, and subscription-specific offers.

## Proposed Azure resources

| Priority | Resource | Quantity | Baseline configuration | Reason |
|---|---|---:|---|---|
| Required | Azure Container Apps environment | 1 | Consumption workload profile | Shared runtime and internal network for both FastAPI applications |
| Required | Container App: processor | 1 | 0.5 vCPU, 1 GiB, minimum 0 replicas | Receives ZIP files, extracts them, and uploads each extracted file |
| Required | Container App: API | 1 | 0.25 vCPU, 0.5 GiB, minimum 0 replicas | Receives callbacks and lists blobs by UUID |
| Required | Storage account | 1 | General-purpose v2, Standard LRS, Hot access tier | Replaces Azurite and persists extracted files |
| Required | Blob container | 1 | Private | Stores files below the `{uuid}/` prefix |
| Required | Azure Container Registry | 1 | Basic | Stores the shared container image |
| Required | Managed identities and RBAC | 2 identities | System-assigned | Passwordless Blob Storage and registry access |
| Recommended | Log Analytics workspace | 1 | Pay-as-you-go | Container Apps platform and console logs |
| Recommended | Application Insights | 1 | Workspace-based | Request, dependency, exception, and performance telemetry after instrumentation |

Azurite is not deployed to Azure. Azure Blob Storage replaces it. Both applications can use one container image with different startup commands, matching the current Docker Compose behavior.

The API Container App can use internal ingress if only the processor calls it. Public ingress is needed only when external callers require `GET /files/{uuid}`. The processor requires public ingress for uploads unless another gateway fronts it.

## Workbook structure

| Sheet | Purpose |
|---|---|
| `Summary` | Monthly and annual estimate, scenario highlights, and cost chart |
| `Inputs` | Editable workload and configuration assumptions; blue cells are hardcoded inputs and yellow cells need workload confirmation |
| `Cost Model` | Resource-by-resource quantities, rates, base cost, variable cost, and monthly total |
| `Rates` | Azure retail rates, free grants, effective dates, and source links |
| `Architecture` | Required, recommended, and optional Azure resources |

Change scenario values only in blue cells. When changing the Azure region, also replace every applicable value on `Rates` with prices for that region. Formulas reference named cells, so no formula edits are needed for normal scenarios.

## Base cost and variable cost

**Base cost** is incurred even with no traffic. In the scale-to-zero baseline this is primarily the Azure Container Registry Basic daily charge. Setting either Container App to one or more minimum replicas adds idle vCPU and memory to base cost.

**Variable cost** depends on traffic, processing duration, retained data, storage operations, logs, and internet egress. The workbook applies a configurable contingency percentage to variable cost for rate drift and small unmodeled operations.

## Calculation formulas

### Container Apps

For each application:

$$
\text{active vCPU-seconds} = \text{uploads} \times \text{active seconds per upload} \times \text{vCPU per replica}
$$

$$
\text{active GiB-seconds} = \text{uploads} \times \text{active seconds per upload} \times \text{GiB per replica}
$$

The monthly free grants are deducted across both applications before active compute is charged. The workbook models 180,000 vCPU-seconds, 360,000 GiB-seconds, and 2 million requests as shared monthly grants. These grants are subscription-level allowances and may already be partly consumed by other Container Apps environments.

Minimum replicas are modeled as idle for the full month:

$$
\text{idle resource-seconds} = \text{minimum replicas} \times \text{resource allocation} \times \text{days per month} \times 86{,}400
$$

This estimate assumes the configured active duration represents the complete billable processing interval. Measure actual replica CPU, memory, execution time, cold starts, concurrency, and scale behavior during a load test before production approval.

### Blob Storage

Steady-state Hot LRS capacity is approximated as:

$$
\text{stored GB} = \text{uploads per month} \times \frac{\text{extracted MB per upload}}{1024} \times \text{retention months}
$$

This assumes a stable monthly arrival rate and lifecycle deletion at the configured retention boundary. Without a lifecycle management policy or application deletion, storage grows every month.

Each extracted file produces one write operation:

$$
\text{writes} = \text{uploads per month} \times \text{files per upload}
$$

The current flow lists blobs once during callback processing. The base scenario also assumes one direct file-list query, giving two list operations per upload. Blob read operations default to zero because the current API returns names rather than file contents.

### Container Registry

The registry base cost is:

$$
\text{ACR base} = \text{Basic daily rate} \times \text{days per month}
$$

Stored image layers above the included allowance are charged per GB-month. The workbook assumes one shared image and 1 GB of unique retained layers.

### Observability

Log Analytics ingestion is calculated after the modeled free allowance. Retention charges apply only above the included interactive retention period. Application Insights is workspace-based, so its telemetry volume is represented by the Log Analytics ingestion input rather than a second ingestion charge.

The application does not currently include Application Insights instrumentation. Keep the resource as recommended, then measure actual telemetry volume after adding instrumentation. Verbose per-file logs can materially increase ingestion cost.

### Network traffic

ZIP uploads are inbound internet traffic and have a zero transfer rate in the model. Internet egress covers API response payloads and any future blob downloads. The formula uses progressive Brazil South standard data-transfer tiers after the free allowance.

Internal communication between the two Container Apps in the same environment and region is not modeled as internet egress.

## Inputs that require validation

The most sensitive assumptions are highlighted yellow in the workbook:

- ZIP uploads per month
- Average compressed and extracted size
- Average number of extracted files
- Processor and API active duration
- Blob retention period
- Log ingestion volume
- Internet response or download volume

Use production-like load tests to record request count, processor duration, peak memory, extracted bytes, file count, and logs generated. Replace the workbook assumptions with p50 or average values for a budget estimate and with p95 values for a conservative capacity scenario.

## Rebuild the workbook

From the repository root, run:

```powershell
uv run python docs/generate_azure_cost_workbook.py
```

The script recreates `docs/azure-cost-estimate.xlsx`. It uses formulas rather than hardcoded calculated totals, so Excel recalculates the estimate when inputs change.

## Updating retail rates

Use the Azure Retail Prices API and filter by service, region, and consumption price type. For example, the Container Apps source used by this estimate is:

```text
https://prices.azure.com/api/retail/prices?$filter=serviceName%20eq%20%27Azure%20Container%20Apps%27%20and%20armRegionName%20eq%20%27brazilsouth%27%20and%20priceType%20eq%20%27Consumption%27
```

Update the blue rate and allowance cells on `Rates`, including effective dates. Preserve each meter's unit: per second, per GiB-second, per million requests, per 10,000 operations, per GB-month, or per day.

## Exclusions and optional additions

The estimate excludes the following because requirements are not yet defined:

- Azure support plans, taxes, and negotiated discounts
- Front Door, Web Application Firewall, API Management, or DDoS Protection
- Private endpoints, NAT Gateway, private DNS, or dedicated network infrastructure
- Zone redundancy, multi-region disaster recovery, backup copies, and geo-redundant storage
- Key Vault operations; Key Vault is unnecessary if managed identity removes all application secrets
- Defender for Cloud and registry image scanning
- CI/CD runners and build minutes
- Engineering and operations labor

Add these only after the security, SLA, recovery, and network requirements are known. For a production deployment, replace storage connection strings with managed identity and grant the least-privilege Blob data role.

## Validation after deployment

Once the solution has at least 28 days of Azure billing history, compare the workbook with actual Cost Management data at the resource-group scope. Use daily actual cost grouped by service or resource, then replace assumptions with observed metrics. Azure Cost Management forecast can project future totals but does not support grouped forecast results; use grouped historical queries for variance analysis.