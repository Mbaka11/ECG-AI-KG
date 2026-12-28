from digitise.data_dir import find_data_dir


def test_the_data_folder_is_found(tmp_path, monkeypatch):
    monkeypatch.delenv("ECG_DATA_DIR", raising=False)
    repo, beside = tmp_path / "project", tmp_path / "data"
    repo.mkdir()
    beside.mkdir()
    assert find_data_dir(repo) == repo / "data", "the data folder of another project is not ours"
    (beside / "third_party/ECG-Digitiser").mkdir(parents=True)
    assert find_data_dir(repo) == beside
    (repo / "data").mkdir()
    assert find_data_dir(repo) == repo / "data"
    monkeypatch.setenv("ECG_DATA_DIR", str(tmp_path / "x"))
    assert find_data_dir(repo) == tmp_path / "x"
