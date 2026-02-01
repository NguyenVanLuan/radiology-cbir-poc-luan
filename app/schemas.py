from pydantic import BaseModel
from typing import List, Optional

class UploadRequest(BaseModel):
    file_name: str
    diagnosis: Optional[str] = None
    modality: Optional[str] = None
    body_part: Optional[str] = None

class SearchResponseItem(BaseModel):
    id: int
    series_uid: str
    file_name: str
    diagnosis: Optional[str]
    modality: Optional[str]
    body_part: Optional[str]
    distance: float

class SearchResponse(BaseModel):
    results: List[SearchResponseItem]
