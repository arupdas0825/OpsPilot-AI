# OpsPilot AI 2.0 — Business ROI Simulation Report

> **Disclaimer:** Figures below represent a **hypothetical business simulation** computed by `backend/services/roi.py` (`calculate_roi`) using configurable operational assumptions. They are not audited production financials for Startek or any client.

## 1. Baseline Assumptions
| Parameter | Value |
| --- | --- |
| Operations Team Size | 100 employees |
| Daily Customer Interactions | 5,000 / day |
| Average Handling Time (AHT) | 6.0 minutes |
| Monthly Working Days | 26 days |
| Eligible Routine Share | 70% |
| Routine Automation Rate | 85% |
| Fully Loaded Agent Cost | \$6.50 / hour |
| AI API Cost | \$1.80 / 1,000 interactions |
| Monthly Server Infrastructure | \$650 / month |
| Human QA / Spot Review | 12% of automated cases @ 1.5 min |
| Monthly Maintenance & Ops | \$900 / month |

## 2. Simulated Operational Impact (Computed Live)
- **Total Monthly Interactions:** 130,000
- **Automated Routine Interactions / Day:** **2,975**
- **Automated Routine Interactions / Month:** **77,350**
- **Gross Handling Hours Saved / Month:** **7,735.0 hours**
- **Human Review Hours / Month:** 232.05 hours
- **Net Handling Hours Saved / Month:** **7,502.95 hours** (~**36.1 FTE** equivalent capacity freed for high-value escalations)

## 3. Monthly Financial Summary
| Line Item | Monthly Amount (USD) |
| --- | --- |
| Gross Labor Value Freed | \$50,277.50 |
| AI API Cost | -\$234.00 |
| Server Infrastructure | -\$650.00 |
| Human Review Cost | -\$1,508.33 |
| Maintenance & Monitoring | -\$900.00 |
| **Total AI OpEx** | **\$3,292.33** |
| **Net Monthly Operational Savings** | **\$46,985.17** (~₹39,46,754 INR @ ₹84/\$) |
| **First-year net after 75% and 90% ramp in months 1 and 2** | **\$546,224.91** |
| **Simulated ROI** | **1,427.1%** |
| **Estimated Payback Period** | **1.8 days** |
