Copy your challenge dataset files into this folder:

```
data/
├── clips/                    # CCTV MP4 files from the challenge ZIP
│   └── STORE_BLR_002/
│       ├── CAM_ENTRY_01/
│       ├── CAM_FLOOR_01/
│       └── CAM_BILLING_01/
├── store_layout.json         # Replace with official file from ZIP
├── pos_transactions.csv      # Replace with official file from ZIP
├── sample_events.jsonl       # Reference schema (included)
└── assertions.py             # Example API tests (included)
```

The included `store_layout.json` and `pos_transactions.csv` are minimal placeholders.
Replace them with the official challenge files for accurate scoring.
