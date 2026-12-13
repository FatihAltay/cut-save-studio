"""Strict metadata-only conversion archive, alongside unchanged schema 1 edits."""
from pydantic import BaseModel,ConfigDict,Field,field_validator
from typing import Literal
from datetime import datetime
from web.convert_api import ConvertSpec
class FileRef(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=4096)
    size:int=Field(gt=0,le=10_000_000_000,strict=True)
    sha256:str=Field(pattern=r'^[a-f0-9]{64}$')
    settings:dict|None=None
    @field_validator('settings')
    @classmethod
    def item_settings(cls,value):
        if value is None:return None
        if 'upload_id' in value or 'operation' in value:raise ValueError('invalid_project')
        spec=ConvertSpec.model_validate(dict(value,upload_id='0'*32))
        return spec.model_dump(exclude={'upload_id','operation'},exclude_none=True)
class ConversionProject(BaseModel):
    model_config=ConfigDict(extra='forbid')
    schema:Literal[2]
    operation:Literal['convert']
    id:str=Field(pattern=r'^[a-f0-9-]{32,36}$')
    name:str=Field(max_length=200)
    created:datetime
    updated:datetime
    revision:int=Field(ge=0,strict=True)
    files:list[FileRef]=Field(max_length=40)
    settings:dict
def metadata(raw):
    p=ConversionProject.model_validate(raw)
    if not p.created.tzinfo or not p.updated.tzinfo:raise ValueError('invalid_project')
    if 'upload_id' in p.settings or 'operation' in p.settings:raise ValueError('invalid_project')
    spec=ConvertSpec.model_validate(dict(p.settings,upload_id='0'*32))
    result=p.model_dump(mode='json',exclude_none=True)
    result['settings']=spec.model_dump(exclude={'upload_id','operation'},exclude_none=True)
    return result

