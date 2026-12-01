from study_assistant.core.model_manager import ModelManager


class FakeModel:
    def __init__(self, name, log):
        self.name, self.log = name, log
        log.append(f"load {name}")

    def close(self):
        self.log.append(f"close {self.name}")


def test_only_one_heavy_model_at_a_time():
    log = []
    mm = ModelManager({
        "llm": (lambda: FakeModel("llm", log), True),
        "llm_4b": (lambda: FakeModel("llm_4b", log), True),
        "embedding": (lambda: FakeModel("embedding", log), False),
    })
    mm.get("embedding")
    mm.get("llm")
    assert sorted(mm.loaded()) == ["embedding", "llm"]   # model nhẹ được ở cạnh model nặng
    mm.get("llm_4b")
    assert sorted(mm.loaded()) == ["embedding", "llm_4b"]
    assert log.index("close llm") < log.index("load llm_4b")  # giải phóng TRƯỚC khi nạp


def test_get_returns_cached_instance():
    log = []
    mm = ModelManager({"llm": (lambda: FakeModel("llm", log), True)})
    assert mm.get("llm") is mm.get("llm")
    assert log == ["load llm"]
    mm.release_all()
    assert mm.loaded() == [] and log[-1] == "close llm"
