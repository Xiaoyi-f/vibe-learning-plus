# 存储层单测 开项目 问答文档 资料 删除迁移 路径越界
import json
import os

import pytest

from app.core.exception import BusinessException
from app.services import storage


# 开新项目 目录 topic.json files 都在 且 preparing 为真
def test_new_topic_creates_files(home):
    slug = storage.new_topic("大模型怎么写字？")
    dir_path = os.path.join(home, slug)
    topic = json.load(open(os.path.join(dir_path, "topic.json"), encoding="utf-8"))
    assert topic["slug"] == slug
    assert topic["preparing"] is True
    assert topic["title"].startswith("大模型怎么写字")
    assert os.path.isdir(os.path.join(dir_path, "files"))
    topics = storage.list_topics(home)
    assert topics[0]["slug"] == slug and topics[0]["preparing"] is True


# 问答文档增删读写 删掉后挪进 _deleted 不是真删
def test_doc_lifecycle(home):
    slug = storage.new_topic("问题")
    qa = {"id": "q1", "at": storage.now_iso(), "q": "复利是什么", "blocks": [{"t": "text", "md": "利滚利"}]}
    storage.put_doc(slug, "qa/q1", qa)
    assert storage.get_doc(slug, "qa/q1")["q"] == "复利是什么"
    docs = storage.list_docs(slug, "qa", "at")
    assert len(docs) == 1 and docs[0]["id"] == "q1"
    listing = storage.list_topics(home)
    assert listing[0]["count"] == 1 and listing[0]["last"] == "复利是什么"
    storage.delete_doc(slug, "qa/q1")
    assert not os.path.exists(os.path.join(home, slug, "data", "qa", "q1.json"))
    moved = os.path.join(home, "_deleted", slug + "-备注", "qa", "q1.json")
    assert os.path.isfile(moved)


# 文档路径越界与非法集合直接拒绝
def test_doc_path_guard(home):
    slug = storage.new_topic("问题")
    with pytest.raises(BusinessException) as err:
        storage.put_doc(slug, "qa/../secret", {})
    assert err.value.code == 40000
    with pytest.raises(BusinessException):
        storage.list_docs(slug, "user", "")


# 读资料 非法相对路径与超大文件被挡
def test_file_guard(home):
    slug = storage.new_topic("问题")
    files_dir = os.path.join(home, slug, "files")
    with open(os.path.join(files_dir, "速查.md"), "w", encoding="utf-8") as fh:
        fh.write("# 速查")
    data = storage.read_file_text(slug, "速查.md")
    assert data["text"] == "# 速查"
    with pytest.raises(BusinessException):
        storage.read_file_text(slug, "../topic.json")
    with open(os.path.join(files_dir, "big.txt"), "w", encoding="utf-8") as fh:
        fh.write("x" * (storage.MAX_FILE_BYTES + 10))
    with pytest.raises(BusinessException) as err:
        storage.read_file_text(slug, "big.txt")
    assert err.value.code == 41300


# 删项目 目录挪进 _deleted 首页不再列
def test_delete_topic_moves_dir(home):
    slug = storage.new_topic("问题")
    storage.delete_topic(slug)
    assert not os.path.exists(os.path.join(home, slug))
    assert storage.list_topics(home) == []
    deleted = os.path.join(home, "_deleted")
    assert len(os.listdir(deleted)) == 1


# 思维模型列表 只收 kept 的 draw 图
def test_list_models(home):
    slug = storage.new_topic("问题")
    qa = {
        "id": "q1",
        "at": storage.now_iso(),
        "q": "问题",
        "thread": "t1",
        "blocks": [
            {"t": "view", "kind": "draw", "kept": storage.now_iso(), "svg": "<svg viewBox='0 0 10 10'></svg>", "title": "模型"},
            {"t": "view", "kind": "draw", "svg": "<svg></svg>"},
            {"t": "view", "kind": "steps", "kept": storage.now_iso(), "svg": "<svg></svg>"},
        ],
    }
    storage.put_doc(slug, "qa/q1", qa)
    models = storage.list_models(home)
    assert len(models) == 1 and models[0]["qa"] == "q1" and models[0]["i"] == 0


# 数据目录用正斜杠写 读资料和写文档都认
def test_forward_slash_home(tmp_path, monkeypatch):
    home = tmp_path / "data"
    monkeypatch.setenv("VIBE_LEARNING_HOME", str(home).replace("\\", "/"))
    slug = storage.new_topic("问题")
    storage.put_doc(slug, "qa/q1", {"id": "q1", "at": storage.now_iso(), "q": "问", "blocks": []})
    assert storage.get_doc(slug, "qa/q1")["q"] == "问"
    os.makedirs(os.path.join(home, slug, "files"), exist_ok=True)
    with open(os.path.join(home, slug, "files", "a.md"), "w", encoding="utf-8") as fh:
        fh.write("# a")
    assert storage.read_file_text(slug, "a.md")["text"] == "# a"


# 来源目录 解析 topic.json 的 sources 只留存在的
def test_source_dirs(home, tmp_path):
    slug = storage.new_topic("问题")
    extra = tmp_path / "repo"
    extra.mkdir()
    dir_path = os.path.join(home, slug)
    topic = storage.read_json(os.path.join(dir_path, "topic.json"))
    topic["sources"] = [{"path": str(extra), "note": "代码"}, {"path": str(tmp_path / "nope"), "note": "不存在"}]
    storage.write_json(os.path.join(dir_path, "topic.json"), topic)
    found = storage.source_dirs(dir_path)
    assert found == [str(extra)]


# 底稿没写好重新来 用最早那一问当原话 状态回到正在准备 错误清掉
def test_restart_prepare(home):
    slug = storage.new_topic("复利是什么")
    dir_path = os.path.join(home, slug)
    topic = storage.read_json(os.path.join(dir_path, "topic.json"))
    topic.pop("preparing", None)
    topic["prepareError"] = "upstream_error The operation was aborted due to timeout"
    storage.write_json(os.path.join(dir_path, "topic.json"), topic)
    storage.put_doc(slug, "qa/q1", {"id": "q1", "at": "2026-12-09T14:40:22.787Z", "q": "复利到底是什么", "blocks": []})
    storage.put_doc(slug, "qa/q2", {"id": "q2", "at": "2026-12-09T15:40:22.787Z", "q": "72 法则是啥", "blocks": []})
    _, question = storage.restart_prepare(slug)
    assert question == "复利到底是什么"
    again = storage.read_json(os.path.join(dir_path, "topic.json"))
    assert again["preparing"] is True and "prepareError" not in again
    with pytest.raises(BusinessException) as err:
        storage.restart_prepare(slug)
    assert err.value.code == 40900


# 已经有底稿就不再重来 越界 slug 也要挡住
def test_restart_prepare_guard(home):
    slug = storage.new_topic("问题")
    dir_path = os.path.join(home, slug)
    topic = storage.read_json(os.path.join(dir_path, "topic.json"))
    topic.pop("preparing", None)
    topic["brief"] = "已经写好的底稿"
    storage.write_json(os.path.join(dir_path, "topic.json"), topic)
    with pytest.raises(BusinessException) as err:
        storage.restart_prepare(slug)
    assert err.value.code == 40900
    with pytest.raises(BusinessException) as bad:
        storage.restart_prepare("../etc")
    assert bad.value.code == 40400
