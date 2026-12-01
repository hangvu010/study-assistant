from study_assistant.model_manager import ModelManager


class _Heavy:
    alive: list[str] = []

    def __init__(self, name: str) -> None:
        self.name = name
        _Heavy.alive.append(name)

    def close(self) -> None:
        if self.name in _Heavy.alive:
            _Heavy.alive.remove(self.name)


def test_chi_mot_model_nang():
    _Heavy.alive = []
    manager = ModelManager()
    with manager.use("embed", lambda: _Heavy("embed")):
        assert _Heavy.alive == ["embed"]
        assert manager.loaded_name == "embed"
    with manager.use("llm", lambda: _Heavy("llm")):
        assert _Heavy.alive == ["llm"]
    with manager.use("llm", lambda: _Heavy("llm-khong-tai-lai")):
        # Cùng tên thì giữ object cũ, không dựng thêm.
        assert _Heavy.alive == ["llm"]


def test_giu_model_khi_hoi_lien_tiep():
    built = []

    def factory():
        built.append("x")
        return _Heavy("giu")

    _Heavy.alive = []
    manager = ModelManager()
    with manager.use("giu", factory):
        pass
    with manager.use("giu", factory):
        pass
    assert built == ["x"]
