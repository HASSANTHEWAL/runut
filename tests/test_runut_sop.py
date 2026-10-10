from pathlib import Path

import pytest

from runut.sop import load_sop, split_sentences

SOP = Path(__file__).resolve().parents[1] / "fixtures" / "sop" / "reimbursement.txt"


def test_sample_sop_is_numbered_k1_to_k10():
    sentences = split_sentences(load_sop(SOP))
    assert [s.id for s in sentences] == [f"K{i}" for i in range(1, 11)]
    assert sentences[0].text == "Prosedur Penggantian Biaya Perjalanan Dinas"  # title line
    # List markers ("1.") are removed; the sentence text stays as written.
    assert sentences[1].text.startswith("Karyawan mengisi formulir")


def test_abbreviations_and_numbers_do_not_end_a_sentence():
    sentences = split_sentences(load_sop(SOP))
    k2 = sentences[1].text
    assert "(tiket, kuitansi hotel, dll.) paling lambat" in k2  # "dll." inside brackets
    k8 = sentences[7].text
    assert "No. 12 Tahun 2024" in k8 and "Rp 1.250.000 per malam." in k8


def test_splits_running_text_into_sentences():
    text = "Staf mengisi formulir. Bpk. Andi memeriksanya! Apakah lengkap? Ya, dsb. lalu selesai."
    assert [s.text for s in split_sentences(text)] == [
        "Staf mengisi formulir.",
        "Bpk. Andi memeriksanya!",
        "Apakah lengkap?",
        "Ya, dsb. lalu selesai.",
    ]


def test_list_items_without_full_stop_are_separate_sentences():
    text = "Langkah:\n- Isi formulir\n- Kirim formulir\na) Arsipkan berkas"
    assert [s.text for s in split_sentences(text)] == [
        "Langkah:", "Isi formulir", "Kirim formulir", "Arsipkan berkas",
    ]


def test_wrapped_lines_inside_one_sentence_are_joined():
    text = "1. Karyawan mengisi formulir\n   dan mengirimnya ke atasan.\n2. Atasan memeriksa."
    assert [s.text for s in split_sentences(text)] == [
        "Karyawan mengisi formulir dan mengirimnya ke atasan.",
        "Atasan memeriksa.",
    ]


def test_rejects_unknown_file_types(tmp_path):
    bad = tmp_path / "sop.rtf"
    bad.write_text("x")
    with pytest.raises(ValueError, match=".txt, .pdf or .docx"):
        load_sop(bad)


def test_reads_docx(tmp_path):
    import docx

    doc = docx.Document()
    doc.add_paragraph("Karyawan mengisi formulir.")
    doc.add_paragraph("Atasan memeriksa formulir.")
    path = tmp_path / "sop.docx"
    doc.save(path)
    assert [s.text for s in split_sentences(load_sop(path))] == [
        "Karyawan mengisi formulir.", "Atasan memeriksa formulir.",
    ]
