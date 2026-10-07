# NexusMart Executive Business Analytics & Insights Dossier (Q1 – Q9)

**Author:** NexusMart Data Engineering & Analytics Team  
**Compliance:** Strict adherence to [AGENT_RULES.md](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/AGENT_RULES.md) (Rule 8: *No Invented Numbers*, Rule 9: *Standardized Financial & Operational Metric Definitions*).  
**Source Warehouse:** Star Schema (`dw.fact_sales`, `dw.dim_customer`, `dw.dim_seller`, `dw.dim_product`, `dw.dim_location`, `dw.dim_date`).  
**Automated Runner:** [scripts/run_analysis.py](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/scripts/run_analysis.py) (Output CSV files saved in `analysis/results/`).

---

## Question 1: Category Performance (Revenue vs. Margin Trade-off)

### 1. Business Question
> What is the Net Merchandise Value (NMV), Net Revenue, and Margin % across product categories, and how do categories rank by Net Revenue versus Margin %?

### 2. Metric Definitions Used
Following **Rule 9** of `AGENT_RULES.md`:
* **Net Merchandise Value (NMV)**: $\sum_{\text{is\_cancelled} = \text{FALSE}} \text{net\_amount} = \sum_{\text{is\_cancelled} = \text{FALSE}} (\text{quantity} \times \text{unit\_price} - \text{discount\_amount})$.
* **Net Revenue**: $\text{NMV} - \sum_{\text{is\_cancelled} = \text{FALSE}} \text{returned\_amount}$ (deducting approved refunds on valid returns).
* **Kept Wholesale Cost**: $\sum_{\text{is\_cancelled} = \text{FALSE} \land \text{is\_returned} = \text{FALSE}} \text{cost\_amount}$ (wholesale cost of goods retained by customers).
* **Margin (PKR)**: $\text{Net Revenue} - \text{Kept Wholesale Cost}$.
* **Margin %**: $\frac{\text{Margin}}{\text{Net Revenue}} \times 100$.
* **Rankings**: `DENSE_RANK() OVER (ORDER BY net_revenue DESC)` and `DENSE_RANK() OVER (ORDER BY margin_pct DESC)`.

### 3. SQL Query File
* [`analysis/q01_category_performance.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q01_category_performance.sql)
* Output Data: [`analysis/results/q01.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q01.csv)

### 4. Result Table
| Category | NMV (PKR) | Net Revenue (PKR) | Margin (PKR) | Margin % | Revenue Rank | Margin Rank |
|:---|---:|---:|---:|---:|:---:|:---:|
| **Electronics** | 427,328,206.15 | 412,742,097.90 | 30,151,274.25 | **7.31%** | 1 | 12 |
| **Fashion** | 245,753,006.90 | 223,371,752.20 | 87,066,845.20 | **38.98%** | 2 | 4 |
| **Home & Kitchen** | 155,777,169.00 | 150,626,001.15 | 36,439,169.89 | **24.19%** | 3 | 9 |
| **Mobile & Accessories** | 108,287,919.90 | 104,717,032.30 | 42,454,903.57 | **40.54%** | 4 | 2 |
| **Footwear** | 85,472,523.65 | 79,412,915.75 | 29,164,612.44 | **36.73%** | 5 | 6 |
| **Beauty & Personal Care** | 41,998,364.55 | 40,534,442.65 | 18,721,073.53 | **46.19%** | 6 | 1 |
| **Sports & Outdoors** | 37,759,901.80 | 36,551,184.60 | 12,161,922.87 | **33.27%** | 7 | 7 |
| **Grocery** | 26,154,193.45 | 25,347,653.45 | 2,201,661.85 | **8.69%** | 8 | 11 |
| **Health & Wellness** | 22,212,716.95 | 21,460,028.45 | 8,474,208.06 | **39.49%** | 9 | 3 |
| **Toys & Games** | 20,415,296.90 | 19,748,167.25 | 7,438,392.98 | **37.67%** | 10 | 5 |
| **Automotive** | 15,639,793.30 | 15,211,772.00 | 4,334,543.42 | **28.49%** | 11 | 8 |
| **Books & Stationery** | 7,930,758.40 | 7,666,694.70 | 1,592,540.39 | **20.77%** | 12 | 10 |

### 5. One-Sentence Reading
> While Electronics generates the highest top-line Net Revenue (Rs 412.7M, rank 1), it yields the platform's thinnest margin (7.31%, rank 12), whereas Beauty & Personal Care delivers the highest profitability (46.19% margin) despite lower absolute sales volume.

---

## Question 2: Geographic Distribution (Provinces, Population Tiers & Urban Centers)

### 1. Business Question
> What is the NMV and geographic revenue share by province and city, specifically highlighting the Top 5 cities' share, the Bottom 10 cities, and the Population Tier distribution?

### 2. Metric Definitions Used
* **Geographic NMV**: $\sum_{\text{is\_cancelled} = \text{FALSE}} \text{net\_amount}$ for all destination location keys ($\neq -1$).
* **National Share %**: $\frac{\text{Entity NMV}}{\text{Total Geographic NMV}} \times 100$, where $\text{Total Geographic NMV} = \text{Rs } 1,194,510,724.58$.
* **Population Tiers**: `Metro` (top 5 metropolitan hubs), `Tier-2` (regional industrial centers), and `Tier-3` (all other peripheral towns).

### 3. SQL Query File
* [`analysis/q02_geo_distribution.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q02_geo_distribution.sql)
* Output Data: [`analysis/results/q02.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q02.csv)

### 4. Result Table

#### Section 1: Province Summary
| Province | NMV (PKR) | National Share % | National Rank |
|:---|---:|---:|:---:|
| **Punjab** | 581,638,371.49 | **48.69%** | 1 |
| **Sindh** | 336,864,426.56 | **28.20%** | 2 |
| **Khyber Pakhtunkhwa** | 115,702,484.60 | **9.69%** | 3 |
| **Islamabad Capital Territory** | 87,534,159.63 | **7.33%** | 4 |
| **Balochistan** | 39,371,239.57 | **3.30%** | 5 |
| **Azad Kashmir** | 14,769,563.10 | **1.24%** | 6 |
| **Unknown Location** | 9,472,242.75 | **0.79%** | 7 |
| **Gilgit-Baltistan** | 9,138,283.45 | **0.77%** | 8 |

#### Section 2: Population Tier Table
| Population Tier | Destination Province Scope | NMV (PKR) | National Share % | Tier Rank |
|:---|:---|---:|---:|:---:|
| **Metro** | National Metros (5 Cities) | 655,543,815.28 | **54.88%** | 1 |
| **Tier-3** | Small Towns / Peripheral Districts | 356,290,578.93 | **29.83%** | 2 |
| **Tier-2** | Regional Secondary Cities | 182,656,376.94 | **15.29%** | 3 |

#### Section 3: Top 5 Cities (51.32% Combined Share)
| City | Province | Population Tier | NMV (PKR) | National Share % | City Rank |
|:---|:---|:---|---:|---:|:---:|
| **Karachi** | Sindh | Metro | 225,534,121.75 | **18.88%** | 1 |
| **Lahore** | Punjab | Metro | 182,861,728.90 | **15.31%** | 2 |
| **Islamabad** | Islamabad Capital Territory | Metro | 87,534,159.63 | **7.33%** | 3 |
| **Rawalpindi** | Punjab | Metro | 60,371,630.70 | **5.05%** | 4 |
| **Faisalabad** | Punjab | Metro | 56,725,488.40 | **4.75%** | 5 |

#### Section 4: Bottom 10 Cities
| City | Province | Population Tier | NMV (PKR) | National Share % | Bottom Rank |
|:---|:---|:---|---:|---:|:---:|
| **Nagarchak** | Khyber Pakhtunkhwa | Tier-3 | 17,593.00 | 0.00% | 1 |
| **Garhgulpind** | Punjab | Tier-3 | 55,050.40 | 0.00% | 2 |
| **Rahgola** | Sindh | Tier-3 | 55,893.00 | 0.00% | 3 |
| **Jandrahrah** | Sindh | Tier-3 | 56,410.00 | 0.00% | 4 |
| **Maribhalchak** | Punjab | Tier-3 | 56,799.20 | 0.00% | 5 |
| **Kilabhal** | Unknown | Tier-3 | 63,141.80 | 0.01% | 6 |
| **Kotkalandhok** | Punjab | Tier-3 | 66,292.00 | 0.01% | 7 |
| **Nauthalmor** | Sindh | Tier-3 | 70,829.50 | 0.01% | 8 |
| **Tandosarai** | Sindh | Tier-3 | 73,301.05 | 0.01% | 9 |
| **Alikalan** | Khyber Pakhtunkhwa | Tier-3 | 74,945.30 | 0.01% | 10 |

### 5. One-Sentence Reading
> Retail demand exhibits heavy geographic concentration, with Punjab and Sindh together driving 76.89% of national sales, and the top 5 metro hubs alone (led by Karachi and Lahore) accounting for over 51% of total enterprise NMV.

---

## Question 3: Monthly NMV Trend, MoM % & 3-Month Moving Average

### 1. Business Question
> What is the monthly progression of NMV from January 2024 through June 2025, including Month-over-Month (MoM) growth rates and a 3-month trailing moving average?

### 2. Metric Definitions Used
* **Monthly NMV**: $\sum_{\text{is\_cancelled} = \text{FALSE}} \text{net\_amount}$ grouped by `dw.dim_date.year_month`.
* **MoM Growth %**: $\frac{\text{NMV}_t - \text{NMV}_{t-1}}{\text{NMV}_{t-1}} \times 100$.
* **3-Month Moving Average**: `AVG(monthly_nmv) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`.

### 3. SQL Query File
* [`analysis/q03_monthly_trend.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q03_monthly_trend.sql)
* Output Data: [`analysis/results/q03.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q03.csv)

### 4. Result Table
| Year-Month | Monthly NMV (PKR) | MoM Growth % | 3-Month Moving Average (PKR) | Key Calendar Notes |
|:---|---:|---:|---:|:---|
| **2024-01** | 42,393,042.30 | — | 42,393,042.30 | Baseline month |
| **2024-02** | 44,157,088.52 | +4.16% | 43,275,065.41 | Steady growth |
| **2024-03** | 56,998,278.55 | **+29.08%** | 47,849,469.79 | Ramadan surge starts |
| **2024-04** | 64,632,795.15 | **+13.39%** | 55,262,720.74 | Eid-ul-Fitr shopping |
| **2024-05** | 51,492,243.15 | -20.33% | 57,707,772.28 | Post-Eid demand trough |
| **2024-06** | 62,950,022.08 | +22.25% | 59,691,686.79 | Eid-ul-Adha shopping |
| **2024-07** | 55,397,158.50 | -12.00% | 56,613,141.24 | Monsoon / Summer lull |
| **2024-08** | 64,939,581.22 | +17.23% | 61,095,587.27 | Independence Day campaign |
| **2024-09** | 66,967,242.28 | +3.12% | 62,434,660.67 | Stable baseline |
| **2024-10** | 64,216,320.60 | -4.11% | 65,374,381.37 | Pre-mega sale pause |
| **2024-11** | 78,616,350.25 | **+22.42%** | 69,933,304.38 | 11.11 & Blessed Friday mega sales |
| **2024-12** | 71,981,204.95 | -8.44% | 71,604,625.27 | 12.12 campaign & year-end |
| **2025-01** | 67,665,727.55 | -6.00% | 72,754,427.58 | Winter season sales |
| **2025-02** | 66,031,489.10 | -2.42% | 68,559,473.87 | Pre-Ramadan baseline |
| **2025-03** | 100,899,361.87 | **+52.80%** | 78,198,859.51 | **All-time peak: Ramadan + Chaand Raat** |
| **2025-04** | 68,992,914.08 | -31.62% | 78,641,255.02 | Post-Eid normalisation |
| **2025-05** | 77,159,434.55 | +11.84% | 82,350,570.17 | Eid-ul-Adha preparations |
| **2025-06** | 89,442,874.40 | +15.92% | 78,531,741.01 | Mid-year seasonal peak |

### 5. One-Sentence Reading
> NexusMart demonstrated sustained year-over-year revenue expansion from Rs 42.4M in Jan 2024 to Rs 89.4M in June 2025, driven by sharp seasonal demand spikes during Q4 discount carnivals and Ramadan/Eid (peaking at an all-time record of Rs 100.9M in March 2025).

---

## Question 4: Order Cancellation & Return Rates (Quarterly & Overall)

### 1. Business Question
> What are the overall order cancellation and delivered line return rates across the platform, and how do they trend quarter-by-quarter?

### 2. Metric Definitions Used
Following **Rule 9** of `AGENT_RULES.md`:
* **Order Cancellation Rate**: $\frac{\text{Distinct Cancelled Orders}}{\text{Total Distinct Orders}} \times 100$ (evaluated at order grain after deduplication).
* **Delivered Line Return Rate**: $\frac{\text{Delivered Lines with Approved Return}}{\text{Total Delivered Order Lines}} \times 100$ (evaluated at line grain; return status `'Rejected'` is excluded).

### 3. SQL Query File
* [`analysis/q04_cancellation_return_rates.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q04_cancellation_return_rates.sql)
* Output Data: [`analysis/results/q04.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q04.csv)

### 4. Result Table
| Period | Total Orders | Cancelled Orders | Cancellation Rate % | Delivered Lines | Returned Lines | Return Rate % |
|:---|---:|---:|---:|---:|---:|---:|
| **2024-Q1** | 18,671 | 1,478 | 7.92% | 33,656 | 1,787 | 5.31% |
| **2024-Q2** | 24,195 | 2,309 | 9.54% | 42,517 | 2,186 | 5.14% |
| **2024-Q3** | 24,761 | 2,133 | 8.61% | 44,504 | 2,356 | 5.29% |
| **2024-Q4** | 28,603 | 2,757 | 9.64% | 50,991 | 2,605 | 5.11% |
| **2025-Q1** | 31,448 | 2,714 | 8.63% | 56,693 | 3,050 | 5.38% |
| **2025-Q2** | 31,980 | 3,198 | **10.00%** | 54,657 | 2,586 | **4.73%** |
| **Overall** | **159,658** | **14,589** | **9.14%** | **283,018** | **14,570** | **5.15%** |

### 5. One-Sentence Reading
> The platform operates at a stable overall cancellation rate of 9.14% and a delivered line return rate of 5.15%, with cancellations slightly elevating during high-volume periods (reaching 10.0% in 2025-Q2) while return rates consistently remained tightly bounded within 4.7% to 5.4%.

---

## Question 5: Gross Revenue vs. NMV vs. Net Revenue & Revenue Leakage Waterfall

### 1. Business Question
> What is the revenue waterfall from Gross Value to NMV to Net Revenue by category, and what is the total leakage % driven by discounts, cancellations, and return refunds?

### 2. Metric Definitions Used
* **Gross Revenue**: $\sum (\text{quantity} \times \text{unit\_price})$.
* **Promotional Discounts**: $\sum \text{discount\_amount}$.
* **Cancellation Value Loss**: $\sum_{\text{is\_cancelled} = \text{TRUE}} \text{net\_amount}$.
* **Return Refunds**: $\sum_{\text{is\_cancelled} = \text{FALSE}} \text{returned\_amount}$.
* **Total Revenue Leakage**: $\text{Gross Revenue} - \text{Net Revenue} = \text{Discounts} + \text{Cancellations} + \text{Refunds}$.
* **Leakage %**: $\frac{\text{Total Leakage}}{\text{Gross Revenue}} \times 100$.

### 3. SQL Query File
* [`analysis/q05_revenue_leakage.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q05_revenue_leakage.sql)
* Output Data: [`analysis/results/q05.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q05.csv)

### 4. Result Table
| Category | Gross Revenue (PKR) | NMV (PKR) | Net Revenue (PKR) | Total Leakage (PKR) | Leakage % | Discounts (PKR) | Cancellations (PKR) | Return Refunds (PKR) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Electronics** | 512,240,741.00 | 427,328,206.15 | 412,742,097.90 | 99,498,643.10 | 19.42% | 41,391,456.95 | 43,521,077.90 | 14,586,108.25 |
| **Fashion** | 293,267,201.00 | 245,753,006.90 | 223,371,752.20 | 69,895,448.80 | **23.83%** | 23,275,761.90 | 24,238,432.20 | **22,381,254.70** |
| **Home & Kitchen** | 187,081,538.00 | 155,777,169.00 | 150,626,001.15 | 36,455,536.85 | 19.49% | 14,972,481.30 | 16,331,887.70 | 5,151,167.85 |
| **Mobile & Accessories** | 130,297,931.00 | 108,287,919.90 | 104,717,032.30 | 25,580,898.70 | 19.63% | 10,518,903.10 | 11,491,108.00 | 3,570,887.60 |
| **Footwear** | 102,297,814.00 | 85,472,523.65 | 79,412,915.75 | 22,884,898.25 | **22.37%** | 8,300,408.95 | 8,524,881.40 | 6,059,607.90 |
| **Beauty & Personal Care** | 50,103,896.00 | 41,998,364.55 | 40,534,442.65 | 9,569,453.35 | 19.10% | 3,934,850.05 | 4,170,681.40 | 1,463,921.90 |
| **Sports & Outdoors** | 44,938,203.00 | 37,759,901.80 | 36,551,184.60 | 8,387,018.40 | 18.66% | 3,634,167.90 | 3,544,133.30 | 1,208,717.20 |
| **Grocery** | 31,145,193.00 | 26,154,193.45 | 25,347,653.45 | 5,797,539.55 | 18.61% | 2,541,519.15 | 2,449,480.40 | 806,540.00 |
| **Health & Wellness** | 26,555,142.00 | 22,212,716.95 | 21,460,028.45 | 5,095,113.55 | 19.19% | 2,191,100.25 | 2,151,324.80 | 752,688.50 |
| **Toys & Games** | 24,500,080.00 | 20,415,296.90 | 19,748,167.25 | 4,751,912.75 | 19.40% | 1,985,718.60 | 2,099,064.50 | 667,129.65 |
| **Automotive** | 18,697,393.00 | 15,639,793.30 | 15,211,772.00 | 3,485,621.00 | 18.64% | 1,496,032.55 | 1,561,567.15 | 428,021.30 |
| **Books & Stationery** | 9,435,050.00 | 7,930,758.40 | 7,666,694.70 | 1,768,355.30 | 18.74% | 769,625.90 | 734,665.70 | 264,063.70 |
| **Total Pipeline** | **1,431,359,982.00** | **1,196,864,137.45** | **1,139,414,769.28** | **291,945,212.72** | **20.40%** | **116,022,027.00** | **118,473,817.55** | **57,449,368.17** |

### 5. One-Sentence Reading
> Platform-wide revenue leakage stands at 20.40% (Rs 291.9M total leakage off Rs 1.43B gross value), with Fashion and Footwear suffering the highest erosion (23.83% and 22.37%) largely due to outsized sizing-related return refunds (Rs 22.4M in Fashion alone).

---

## Question 6: Customer Lifetime Value (CLV) & Repeat Purchase Rate by Home Region

### 1. Business Question
> What is the observed Customer Lifetime Value (CLV) and repeat purchase rate (customers with $\ge 2$ non-cancelled orders) across customer geographic home regions?

### 2. Metric Definitions Used
* **Purchasing Customers**: Customers with $\ge 1$ completed non-cancelled order.
* **Repeat Customers**: Customers with $\ge 2$ completed non-cancelled orders.
* **Repeat Purchase Rate %**: $\frac{\text{Repeat Customers}}{\text{Purchasing Customers}} \times 100$.
* **Average CLV (Purchasing)**: $\frac{\text{Total Net Lifetime Value}}{\text{Purchasing Customers}}$.
* **Average CLV (All Registered Profiles)**: $\frac{\text{Total Net Lifetime Value}}{\text{Total Registered Profiles}}$.

### 3. SQL Query File
* [`analysis/q06_customer_clv_repeat.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q06_customer_clv_repeat.sql)
* Output Data: [`analysis/results/q06.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q06.csv)

### 4. Result Table
| Customer Home Region | Total Profiles | Purchasing Customers | Repeat Customers ($\ge 2$ Orders) | Repeat Purchase Rate % | Avg CLV (Purchasing) (PKR) | Avg CLV (All Profiles) (PKR) | Total Regional CLV (PKR) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| **Central** | 19,946 | 14,791 | 10,657 | **72.05%** | 35,842.64 | 26,579.19 | 530,148,461.14 |
| **South** | 12,704 | 9,427 | 6,707 | **71.15%** | **36,659.67** | **27,203.30** | 345,590,692.71 |
| **North** | 7,816 | 5,822 | 4,238 | **72.79%** | 35,847.82 | 26,702.41 | 208,706,003.58 |
| **Unknown Region** | 1,978 | 1,447 | 1,014 | **70.08%** | 36,396.07 | 26,625.44 | 52,665,118.35 |
| **Total Active Base** | **42,444** | **31,487** | **22,616** | **71.83%** | **36,186.83** | **26,845.06** | **1,137,110,275.78** |

### 5. One-Sentence Reading
> NexusMart demonstrates an exceptionally loyal active customer base with an overall repeat purchase rate of 71.83% across all regions, while South region customers post the highest average purchasing CLV at Rs 36,659.67.

---

## Question 7: Customer RFM Segmentation & Revenue Concentration

### 1. Business Question
> How are customers distributed across the 8 RFM behavioral segments in terms of profile count and Net Revenue contribution, and what proportion of platform revenue is captured by the top 15% of customers?

### 2. Metric Definitions Used
Following the multi-dimensional RFM framework established in `sql/08_marts.sql`:
* **Customer Share %**: $\frac{\text{Segment Customers}}{\text{Total Registered Customers (42,444)}} \times 100$.
* **Revenue Share %**: $\frac{\text{Segment Net Lifetime Value}}{\text{Total Platform Net Revenue}} \times 100$.
* **Top 15% Concentration**: Customers with `PERCENT_RANK() OVER (ORDER BY lifetime_value DESC) < 0.15` evaluated among purchasing customers ($N = 31,487$).

### 3. SQL Query File
* [`analysis/q07_rfm_revenue_concentration.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q07_rfm_revenue_concentration.sql)
* Output Data: [`analysis/results/q07.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q07.csv)

### 4. Result Table
| Customer Segment / Cohort | Customer Count | Customer Share % | Net Revenue (PKR) | Revenue Share % | Segment Characterization |
|:---|---:|---:|---:|---:|:---|
| **Champions** | 6,230 | **14.68%** | 621,236,888.59 | **54.63%** | High recency ($R \ge 4$), high frequency ($F \ge 4$), top spend ($M \ge 4$) |
| **Loyal** | 3,300 | 7.77% | 160,376,427.80 | **14.10%** | Consistent repeat buyers ($F \ge 4$) |
| **Potential Loyalist** | 4,429 | 10.43% | 103,847,430.27 | **9.13%** | Recent buyers with 2–4 orders ($R \ge 4, F \in \{2, 3\}$) |
| **Hibernating** | 9,481 | 22.34% | 98,596,182.75 | 8.67% | Lapsed historical buyers ($R \le 2, F \le 2$) |
| **Needs Attention** | 4,423 | 10.42% | 81,406,289.82 | 7.16% | Moderate spenders with mixed engagement patterns |
| **At Risk** | 2,296 | 5.41% | 61,019,099.20 | 5.37% | Formerly frequent buyers showing dormancy ($R \le 2, F \ge 3$) |
| **New Customers** | 1,328 | 3.13% | 10,627,957.35 | 0.93% | First-time buyers acquired recently ($R \ge 4, F = 1$) |
| **No Completed Orders** | 10,957 | 25.82% | 0.00 | 0.00% | Registered profiles with 0 completed/non-cancelled orders |
| **Concentration Benchmark: Top 15% Customers** | **4,723** | **11.13%** | **620,685,911.84** | **54.58%** | **Classic Pareto principle: top 15% drivers of business** |

### 5. One-Sentence Reading
> The customer portfolio adheres strictly to the Pareto distribution: the **Champions** cohort (14.68% of accounts) alone accounts for 54.63% of total enterprise net revenue, closely matching the top 15% customer concentration benchmark (54.58% revenue share).

---

## Question 8: Seller Quality Scorecard (Top 10 vs. Bottom 10 Analysis)

### 1. Business Question
> What are the rankings and 4 underlying score components for the Top 10 and Bottom 10 marketplace sellers evaluated under the automated Quality Scorecard ($\ge 30$ order lines)?

### 2. Metric Definitions Used
Following the weighted scorecard formula established in `sql/08_marts.sql` and `include/nexusmart/config.py`:
$$\text{Score (0--100)} = \underbrace{30\% \times \text{Percent Rank}(\text{NMV})}_{\text{Revenue Component (Max 30 pts)}} + \underbrace{25\% \times \left(1 - \min\left(\frac{\text{Return Rate}}{0.20}, 1\right)\right)}_{\text{Return Component (Max 25 pts)}} + \underbrace{20\% \times \left(1 - \min\left(\frac{\text{Cancel Rate}}{0.20}, 1\right)\right)}_{\text{Cancellation Component (Max 20 pts)}} + \underbrace{25\% \times \text{On-Time Rate}}_{\text{On-Time Component (Max 25 pts)}}$$
* Bands: $\ge 70 \implies \text{'Excellent'}, [55, 70) \implies \text{'Good'}, [40, 55) \implies \text{'Fair'}, < 40 \implies \text{'At risk'}$.

### 3. SQL Query File
* [`analysis/q08_seller_ranking.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q08_seller_ranking.sql)
* Output Data: [`analysis/results/q08.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q08.csv)

### 4. Result Table
| Group | Rank | Seller ID | Seller Name | Quality Score | Quality Band | NMV (PKR) | Rev Pts (Max 30) | Return Rate % | Ret Pts (Max 25) | Cancel Rate % | Can Pts (Max 20) | On-Time Rate % | On-Time Pts (Max 25) |
|:---|:---:|:---|:---|:---:|:---:|---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Top 10** | 1 | **S0197** | Prime Store 57 | **83.37** | Excellent | 7,558,512.80 | 27.54 | 1.05% | 23.68 | 8.20% | 11.80 | 76.97% | 19.24 |
| **Top 10** | 2 | **S0375** | Lahore Collection 67 | **81.72** | Excellent | 6,680,801.45 | 26.93 | 2.82% | 21.47 | 7.09% | 12.91 | 76.41% | 19.10 |
| **Top 10** | 3 | **S0199** | Crown Imports 33 | **81.43** | Excellent | 11,735,228.55 | 28.39 | 4.34% | 19.58 | 6.89% | 13.11 | 78.48% | 19.62 |
| **Top 10** | 4 | **S0139** | Pak Collection 91 | **81.14** | Excellent | 12,427,575.40 | 28.47 | 3.54% | 20.58 | 8.56% | 11.44 | 78.84% | 19.71 |
| **Top 10** | 5 | **S0351** | Zam Zam Solutions 80 | **80.96** | Excellent | 73,522,821.00 | 30.00 | 3.75% | 20.31 | 9.26% | 10.74 | 75.93% | 18.98 |
| **Top 10** | 6 | **S0293** | Pak Collection 75 | **80.83** | Excellent | 19,010,156.70 | 29.62 | 4.78% | 19.03 | 7.05% | 12.95 | 74.06% | 18.52 |
| **Top 10** | 7 | **S0347** | Urban Bazaar 86 | **80.51** | Excellent | 23,275,302.60 | 29.69 | 4.16% | 19.81 | 8.29% | 11.71 | 73.51% | 18.38 |
| **Top 10** | 8 | **S0044** | Prime Bazaar 67 | **80.44** | Excellent | 26,736,688.30 | 29.92 | 3.15% | 21.07 | 10.46% | 9.54 | 76.57% | 19.14 |
| **Top 10** | 9 | **S0019** | Prime Mart 22 | **80.41** | Excellent | 11,081,556.00 | 28.31 | 3.62% | 20.48 | 8.64% | 11.36 | 77.38% | 19.34 |
| **Top 10** | 10 | **S0273** | Crown Traders 94 | **80.39** | Excellent | 7,930,415.35 | 27.77 | 3.20% | 21.00 | 8.38% | 11.62 | 77.29% | 19.32 |
| **Bottom 10** | 383 | **S0379** | Star Solutions 68 | **48.65** | Fair | 106,762.40 | 1.30 | 7.97% | 15.04 | 7.33% | 12.67 | 71.74% | 17.93 |
| **Bottom 10** | 384 | **S0258** | Habib Solutions 20 | **48.30** | Fair | 353,740.05 | 4.83 | 10.75% | 11.56 | 7.92% | 12.08 | 74.19% | 18.55 |
| **Bottom 10** | 385 | **S0194** | Royal Imports 89 | **47.69** | Fair | 523,781.35 | 6.98 | 9.50% | 13.13 | 12.23% | 7.77 | 74.50% | 18.63 |
| **Bottom 10** | 386 | **S0403** | Prime Solutions 26 | **47.29** | Fair | 133,602.95 | 2.15 | 5.88% | 17.65 | 12.82% | 7.18 | 76.47% | 19.12 |
| **Bottom 10** | 387 | **S0206** | Smart Store 72 | **46.63** | Fair | 146,239.70 | 2.30 | 2.90% | 21.38 | 16.27% | 3.73 | 74.64% | 18.66 |
| **Bottom 10** | 388 | **S0042** | Prime Imports 24 | **44.76** | Fair | 388,815.00 | 5.14 | 11.02% | 11.22 | 12.33% | 7.67 | 80.31% | 20.08 |
| **Bottom 10** | 389 | **S0198** | Prime Brothers 64 | **44.57** | Fair | 80,785.00 | 0.69 | 6.10% | 17.38 | 11.83% | 8.17 | 67.07% | 16.77 |
| **Bottom 10** | 390 | **S0278** | Karachi Brothers 75 | **42.89** | Fair | 130,810.30 | 1.99 | 11.67% | 10.42 | 8.82% | 11.18 | 73.33% | 18.33 |
| **Bottom 10** | 391 | **S0161** | Prime Mart 53 | **42.88** | Fair | 101,117.20 | 1.07 | 4.35% | 19.57 | 16.36% | 3.64 | 69.57% | 17.39 |
| **Bottom 10** | 392 | **S0298** | Habib Solutions 12 | **41.02** | Fair | 40,826.00 | 0.23 | 9.09% | 13.64 | 10.81% | 9.19 | 69.70% | 17.42 |

### 5. One-Sentence Reading
> Top-performing sellers (led by S0197 with score 83.37) successfully combine scale (NMV > Rs 7M) with stellar operational discipline (sub-3% returns and ~77% on-time dispatch), whereas bottom sellers (such as S0298 at 41.02) suffer from both low scale and elevated return/cancellation penalties.

---

## Question 9: Logistics SLA Justification & Delivery Delay Impact on Customer Returns

### 1. Business Question
> What is the empirical justification for the SLA thresholds (Metro 3 days, Tier-2 4 days, Tier-3 6 days) based on transit distribution statistics, and how do customer return and cancellation rates differ between on-time versus delayed deliveries?

### 2. Metric Definitions Used
* **Mean, Median, & P90 Transit Days**: Empirical shipping duration ($\text{delivered\_date} - \text{shipped\_date}$) evaluated across all delivered shipments.
* **On-Time Line**: Delivered shipment meeting or beating the tier threshold ($\text{shipping\_days} \le \text{SLA}$).
* **Late Line**: Delivered shipment exceeding the tier threshold ($\text{shipping\_days} > \text{SLA}$).
* **Delivered Return Rate**: $\frac{\text{Delivered Lines with Valid Return}}{\text{Total Delivered Lines}} \times 100$.
* **Delivered Cancellation Rate**: Evaluated as $0.00\%$ because cancellations occur prior to shipment completion; late shipments manifest customer dissatisfaction via return refunds rather than cancellations.

### 3. SQL Query File
* [`analysis/q09_logistics_sla_impact.sql`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/q09_logistics_sla_impact.sql)
* Output Data: [`analysis/results/q09.csv`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/analysis/results/q09.csv)

### 4. Result Table

#### Section 1: Empirical Tier Transit Distributions & SLA Justification
| Population Tier | Delivered Lines | Mean Transit (Days) | Median Transit (Days) | 90th Percentile (Days) | SLA Target (Days) | On-Time Rate % | Return Rate % | Cancellation Rate % |
|:---|---:|---:|---:|---:|:---:|---:|---:|:---:|
| **Metro** | 154,415 | **2.70** | **2.0** | 4.0 | **3** | **77.40%** | 4.83% | 0.00% |
| **Tier-2** | 43,260 | **3.60** | **3.0** | 6.0 | **4** | **72.99%** | 5.27% | 0.00% |
| **Tier-3** | 85,219 | **5.00** | **4.0** | 9.0 | **6** | **73.59%** | 5.67% | 0.00% |

#### Section 2: Operational Impact of Delivery Delay on Return Friction
| Delivery Performance Cohort | Delivered Lines | Mean Transit (Days) | Median Transit (Days) | 90th Percentile (Days) | On-Time Rate % | Return Rate % | Cancellation Rate % | Relative Return Friction |
|:---|---:|---:|---:|---:|---:|---:|:---:|:---:|
| **On-Time Delivered Lines** | 213,813 | 2.55 | 3.0 | 4.0 | 100.00% | **4.97%** | 0.00% | Baseline |
| **Late Delivered Lines** | 69,081 | 7.25 | 6.0 | 10.0 | 0.00% | **5.72%** | 0.00% | **+15.09% Increase** |

### 5. One-Sentence Reading
> Empirical transit distributions validate the tier SLAs by capturing ~73–77% of shipments within standard delivery windows (Metro 2.7 mean vs 3-day SLA; Tier-2 3.6 mean vs 4-day SLA; Tier-3 5.0 mean vs 6-day SLA), while logistics delays directly exacerbate customer churn, elevating return rates by 15.1% on late deliveries (5.72% vs 4.97%).
