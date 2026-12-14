### Banco Comparativo: Extracción de Facturas en Español (20 Facturas, `format='json'`, $T=0.236$)

| Puesto | Modelo Local | Exactas (3 campos) | Precisión | Err Base | Err IVA | Err Total | Latencia Media |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `oasis-crm:1.5b` | 20/20 | **100.0%** | 0 | 0 | 0 | 3525.9 ms |
| 2 | `aether:1.5b` | 19/20 | **95.0%** | 1 | 1 | 1 | 3341.1 ms |
| 3 | `oasis-sovereign:1.5b` | 19/20 | **95.0%** | 0 | 1 | 1 | 3703.2 ms |
| 4 | `aether:fast` | 17/20 | **85.0%** | 0 | 3 | 3 | 4241.1 ms |
| 5 | `oasis-flash:0.5b` | 16/20 | **80.0%** | 0 | 4 | 2 | 4444.0 ms |
| 6 | `hf.co/UniversalMetricMismatch/Qwen2.5-0.5B-Instruct-V-CORE-L1-GGUF:latest` | 0/20 | **0.0%** | 20 | 10 | 20 | 2639.3 ms |

### OVRP v2.1 Audit Report — `FACTURAS_ES_6MODELS_OVRP_V2_1`

| Metric | Value |
| :--- | :--- |
| **Verdict** | `CONFIRMADO` |
| **Reason** | `ALL_SEEDS_PASSED_WITH_INTERNAL_CONTROL` |
| **Bootstrap 95% CI** | `[0.047619, 0.047619]` |
| **Delivery Gate** | `100.0%` (min `95.0%)` |
| **Auditor Version** | `2.2.1` |
