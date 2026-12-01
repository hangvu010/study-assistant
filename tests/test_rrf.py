from study_assistant.rrf import fuse


def test_rrf_uu_tien_id_dung_dau_ca_hai_danh_sach():
    fused = fuse([[1, 2, 3], [2, 1, 4]])
    assert fused[0][0] == 1 or fused[0][0] == 2
    scores = dict(fused)
    # id 1 và 2 đều có hạng cao hơn 3 và 4
    assert scores[1] > scores[3]
    assert scores[2] > scores[4]


def test_rrf_mot_danh_sach_giu_thu_tu():
    fused = fuse([[10, 20, 30]])
    assert [item[0] for item in fused] == [10, 20, 30]


def test_rrf_rong():
    assert fuse([[], []]) == []
