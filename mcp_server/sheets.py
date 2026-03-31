"""Google Sheets v4 helper — service account auth."""

import json, os
from typing import Any
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES         = ["https://www.googleapis.com/auth/spreadsheets"]
SPREADSHEET_ID = os.environ["SPREADSHEET_ID"]
SHEET_NAME     = os.environ.get("SHEET_NAME", "Notes")
HEADERS        = ["Timestamp","Topic","Definition","Key Points","Important Terms","Formulas","Summary"]

def _svc():
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if raw:
        creds = service_account.Credentials.from_service_account_info(json.loads(raw), scopes=SCOPES)
    else:
        creds = service_account.Credentials.from_service_account_file(
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"], scopes=SCOPES)
    return build("sheets", "v4", credentials=creds, cache_discovery=False)

class SheetsClient:
    def __init__(self):
        self._s = _svc().spreadsheets()
        self._ensure_headers()

    def _r(self, r=""): return f"{SHEET_NAME}!{r}" if r else SHEET_NAME

    def _ensure_headers(self):
        res = self._s.values().get(spreadsheetId=SPREADSHEET_ID, range=self._r("A1:G1")).execute()
        if not res.get("values"):
            self._s.values().update(spreadsheetId=SPREADSHEET_ID, range=self._r("A1"),
                valueInputOption="RAW", body={"values": [HEADERS]}).execute()

    def append_row(self, row: list) -> dict[str, Any]:
        res = self._s.values().append(spreadsheetId=SPREADSHEET_ID, range=self._r("A1"),
            valueInputOption="RAW", insertDataOption="INSERT_ROWS",
            body={"values": [row]}).execute()
        u = res.get("updates", {})
        return {"updated_range": u.get("updatedRange"), "updated_rows": u.get("updatedRows")}

    def get_all_notes(self) -> list[dict]:
        res = self._s.values().get(spreadsheetId=SPREADSHEET_ID, range=self._r()).execute()
        rows = res.get("values", [])
        if len(rows) <= 1: return []
        h = rows[0]
        return [{h[i].lower().replace(" ","_"): (row[i] if i < len(row) else "")
                 for i in range(len(h))} for row in rows[1:]]