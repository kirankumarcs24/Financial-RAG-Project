# ReguLens Indian Financial Regulatory Evaluation Benchmark — Evaluation Report
**Version:** 1.0.0  |  **Generated:** 2026-11-28 20:11:40 UTC
**Configuration:** Top-K = 5, RRF k = 60, Dense Model = BGE-M3 (1024-dim), Live Generation = False

---

## 1. Retrieval Performance Comparison
Evaluation of **BM25 Sparse**, **BGE-M3 Dense**, and **Hybrid RRF** across 25 benchmark queries at $K=5$:

| Target Query Subset | Evaluated Queries | Retrieval Mode | Recall@K | Precision@K | MRR | nDCG@K |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| Active Regulatory Law | 18 | **BM25 (Sparse)** | 0.8056 | 0.2000 | 0.7333 | 0.7248 |
| Active Regulatory Law | 18 | **BGE-M3 (Dense)** | 0.9167 | 0.2333 | 0.8611 | 0.8405 |
| Active Regulatory Law | 18 | **Hybrid (RRF Fusion)** | 0.8889 | 0.2222 | 0.8241 | 0.8141 |
| Historical Withdrawn Circulars | 3 | **BM25 (Sparse)** | 0.6667 | 0.1333 | 0.6667 | 0.6667 |
| Historical Withdrawn Circulars | 3 | **BGE-M3 (Dense)** | 0.8333 | 0.2000 | 0.8333 | 0.7480 |
| Historical Withdrawn Circulars | 3 | **Hybrid (RRF Fusion)** | 0.8333 | 0.2000 | 1.0000 | 0.8710 |
| All Supported Queries (Active + Historical) | 21 | **BM25 (Sparse)** | 0.7857 | 0.1905 | 0.7238 | 0.7165 |
| All Supported Queries (Active + Historical) | 21 | **BGE-M3 (Dense)** | 0.9048 | 0.2286 | 0.8571 | 0.8273 |
| All Supported Queries (Active + Historical) | 21 | **Hybrid (RRF Fusion)** | 0.8810 | 0.2190 | 0.8492 | 0.8222 |

## 2. Category-Level Retrieval Breakdown (Hybrid RRF)

| Category | Queries | Lifecycle Status | Recall@5 | Precision@5 | MRR | nDCG@5 |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| `historical_withdrawn_2016` | 3 | `withdrawn` | 0.8333 | 0.2000 | 1.0000 | 0.8710 |
| `irdai_pphi_2024` | 6 | `active` | 1.0000 | 0.2333 | 0.8056 | 0.8418 |
| `out_of_domain_abstention` | 4 | `unsupported` | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `rbi_kyc_2025` | 6 | `active` | 0.7500 | 0.2000 | 0.6667 | 0.6696 |
| `sebi_lodr_2024` | 6 | `active` | 0.9167 | 0.2333 | 1.0000 | 0.9309 |

## 3. Abstention & Negative Query Verification
Total Out-of-Domain / Unsupported Queries: **4**

| ID | Query | Expected Action | Ground Truth Chunks | Abstention Observed |
| :--- | :--- | :---: | :---: | :---: |
| `TC-OOD-001` | What are the minimum capital adequacy ratio and licensing prerequ... | `abstain` | 0 (None) | N/A (Retrieval Only) |
| `TC-OOD-002` | What initial margin percentages must authorized dealers collect f... | `abstain` | 0 (None) | N/A (Retrieval Only) |
| `TC-OOD-003` | What are the revised income tax slab rates and standard deduction... | `abstain` | 0 (None) | N/A (Retrieval Only) |
| `TC-OOD-004` | What are the near-month position limits and staggered delivery te... | `abstain` | 0 (None) | N/A (Retrieval Only) |

## 5. Detailed Per-Question Retrieval Results

| ID | Regulator | Category | BM25 Hits@5 | Dense Hits@5 | Hybrid Hits@5 | Hybrid MRR | Hybrid nDCG@5 |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| `TC-RBI-001` | RBI | `rbi_kyc_2025` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-RBI-002` | RBI | `rbi_kyc_2025` | 1 | 1 | 1 | 0.5000 | 0.6309 |
| `TC-RBI-003` | RBI | `rbi_kyc_2025` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-RBI-004` | RBI | `rbi_kyc_2025` | 0 | 1 | 0 | 0.0000 | 0.0000 |
| `TC-RBI-005` | RBI | `rbi_kyc_2025` | 2 | 2 | 2 | 1.0000 | 1.0000 |
| `TC-RBI-006` | RBI | `rbi_kyc_2025` | 0 | 1 | 1 | 0.5000 | 0.3869 |
| `TC-SEBI-001` | SEBI | `sebi_lodr_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-SEBI-002` | SEBI | `sebi_lodr_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-SEBI-003` | SEBI | `sebi_lodr_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-SEBI-004` | SEBI | `sebi_lodr_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-SEBI-005` | SEBI | `sebi_lodr_2024` | 2 | 2 | 2 | 1.0000 | 0.5856 |
| `TC-SEBI-006` | SEBI | `sebi_lodr_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-IRDAI-001` | IRDAI | `irdai_pphi_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-IRDAI-002` | IRDAI | `irdai_pphi_2024` | 1 | 1 | 1 | 0.5000 | 0.6309 |
| `TC-IRDAI-003` | IRDAI | `irdai_pphi_2024` | 2 | 2 | 2 | 1.0000 | 0.9197 |
| `TC-IRDAI-004` | IRDAI | `irdai_pphi_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-IRDAI-005` | IRDAI | `irdai_pphi_2024` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-IRDAI-006` | IRDAI | `irdai_pphi_2024` | 0 | 1 | 1 | 0.3333 | 0.5000 |
| `TC-OOD-001` | RBI | `out_of_domain_abstention` | 0 | 0 | 0 | 0.0000 | 0.0000 |
| `TC-OOD-002` | RBI | `out_of_domain_abstention` | 0 | 0 | 0 | 0.0000 | 0.0000 |
| `TC-OOD-003` | N/A | `out_of_domain_abstention` | 0 | 0 | 0 | 0.0000 | 0.0000 |
| `TC-OOD-004` | SEBI | `out_of_domain_abstention` | 0 | 0 | 0 | 0.0000 | 0.0000 |
| `TC-HIST-001` | RBI | `historical_withdrawn_2016` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-HIST-002` | RBI | `historical_withdrawn_2016` | 1 | 1 | 1 | 1.0000 | 1.0000 |
| `TC-HIST-003` | RBI | `historical_withdrawn_2016` | 0 | 1 | 1 | 1.0000 | 0.6131 |
