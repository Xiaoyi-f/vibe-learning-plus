# 首页与新项目入参出参
from pydantic import BaseModel, Field


class NewTopicRequest(BaseModel):
    # 学习者在首页写的第一句话 最长 4000 字 超了直接 422
    q: str = Field(min_length=1, max_length=4000, description="想学什么 一句话")


class NewTopicData(BaseModel):
    # 新项目目录名 小写字母数字连字符
    slug: str = Field(description="项目 slug")


class DeleteData(BaseModel):
    # 删除只是把目录挪进 _deleted 不是真删
    ok: bool = Field(default=True, description="是否已挪走")
