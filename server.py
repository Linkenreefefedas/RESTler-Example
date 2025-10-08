from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import hashlib

app = FastAPI(title="Notes API", version="1.0.0")

# --------------------------
# Models
# --------------------------
class NoteIn(BaseModel):
    body: str

class NoteOut(BaseModel):
    id: int
    body: str
    checksum: str

class NoteUpdate(BaseModel):
    body: str
    checksum: str  # client-provided checksum of the current version

# --------------------------
# In-memory storage
# --------------------------
DB = {}          # id -> body
NEXT_ID = 1

def checksum(txt: str) -> str:
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()[:8]

# --------------------------
# Endpoints
# --------------------------
@app.post("/api/notes", response_model=NoteOut)
def create_note(note: NoteIn):
    global NEXT_ID
    nid = NEXT_ID
    NEXT_ID += 1
    DB[nid] = note.body
    return {"id": nid, "body": note.body, "checksum": checksum(note.body)}

@app.get("/api/notes/{note_id}", response_model=NoteOut)
def read_note(note_id: int):
    """
    Bug #2（Use-after-free 類型）：
    即使資源不存在（例如已被刪除），仍回 200 並回傳空內容與空字串的 checksum。
    正確行為應為 404，但此處故意保持 200 以便 RESTler 的 UseAfterFreeChecker 觸發。
    """
    if note_id not in DB:
        fake = ""
        return {"id": note_id, "body": fake, "checksum": checksum(fake)}  # <-- 故意錯誤：應該回 404
    body = DB[note_id]
    return {"id": note_id, "body": body, "checksum": checksum(body)}

@app.put("/api/notes/{note_id}", response_model=NoteOut)
def update_note(note_id: int, upd: NoteUpdate):
    """
    Bug #1（PayloadBodyChecker_500）：
    若提供的 checksum 與目前版本一致，故意觸發未處理例外（500）。
    正確行為應拒絕或回 409/400，但此處故意製造 500。
    """
    if note_id not in DB:
        raise HTTPException(status_code=404, detail="not found")
    current_body = DB[note_id]
    current_ck = checksum(current_body)
    if upd.checksum == current_ck:
        1 / 0  # 故意：未處理例外 -> 500
    DB[note_id] = upd.body
    return {"id": note_id, "body": upd.body, "checksum": checksum(upd.body)}

@app.delete("/api/notes/{note_id}")
def delete_note(note_id: int):
    if note_id not in DB:
        raise HTTPException(status_code=404, detail="not found")
    del DB[note_id]
    return {"status": "deleted"}
