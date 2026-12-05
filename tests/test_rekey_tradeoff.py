"""paste and frames --copy-to: the variant WARNINGs offer --rekey, and a note says what it would change (PX-35). An agent
pasting quarters of tiles key for key got five WARNINGs whose --rekey advice would have renamed stand-in keys a game's
fill code reads by letter."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pxart  # noqa: E402

PAL = "L #3a7d44\nE #2b5f8a\nF #c2b280\nD #1e3d2a\nS #8fd3ff\n"
NIGHT = "@variant night\nL #1a3d24\nE #10203a\nF #605840\nD #0f1e15\nS #4060a0\n"
TILES = "@palette pal.px\n@still *\n\n@frame a\nLLLL\nLEEL\nFDDF\nSSSS\n@frame b\n....\n....\n....\n....\n"


def run(*argv):
    try:
        pxart.main([str(a) for a in argv])
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    return 0


def setup(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pal.px").write_text(PAL + NIGHT)
    (tmp_path / "tiles.px").write_text(TILES)
    (tmp_path / "quarter.px").write_text(PAL + "\nLE\nFD\n")  # stand-in keys, no night of its own


def test_shared_palette_pastes_without_a_word(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("paste", "tiles.px:a", "--region", "0,0,2,2", "--into", "tiles.px:b", "--at", "2,2") == 0
    out = capsys.readouterr().out
    assert "WARNING" not in out and "--rekey" not in out


def test_paste_from_a_source_with_no_night_says_it_once(tmp_path, monkeypatch, capsys):
    """PX-47: quarter.px has no night at all, so its keys have no night colors to lose: one note, not a WARNING a
    key, says they take tiles.px's and names the --rekey that would give them new letters."""
    setup(tmp_path, monkeypatch)
    assert run("paste", "quarter.px", "--into", "tiles.px:b", "--at", "0,0") == 0
    lines = capsys.readouterr().out.splitlines()
    assert not [l for l in lines if l.startswith("WARNING")] and "would give those pixels new letters" not in str(lines)
    assert ("note: quarter.px has no variants, so the keys SRC (quarter.px) draws, 'D' 'E' 'F' 'L', take "
            "tiles.px's night colors, as tiles.px's own do (a key-for-key copy); paste --rekey D,E,F,L gives them new "
            "letters instead, which tiles.px's night leaves at their base colors" in lines)
    assert pxart.parse(tmp_path / "tiles.px").frames[1].grid == ["LE..", "FD..", "....", "...."]  # keys kept


def test_paste_says_what_rekey_would_change(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)  # a night of its own that leaves its keys at base: the WARNINGs stay (PX-47)
    (tmp_path / "quarter.px").write_text(PAL + "@variant night\nS #8fd3ff\n\nLE\nFD\n")
    assert run("paste", "quarter.px", "--into", "tiles.px:b", "--at", "0,0") == 0
    lines = capsys.readouterr().out.splitlines()
    warns = [l for l in lines if l.startswith("WARNING")]
    assert len(warns) == 4 and all(w.endswith("gives it a key of its own") for w in warns)
    note = next(l for l in lines if l.startswith("note: paste --rekey"))
    assert note == ("note: paste --rekey D,E,F,L would give those pixels new letters in tiles.px; left off, the keys "
                    "stay (a key-for-key copy) and take tiles.px's variant colors")
    assert lines.index(note) == lines.index(warns[-1]) + 1  # right after the WARNINGs it explains
    assert pxart.parse(tmp_path / "tiles.px").frames[1].grid == ["LE..", "FD..", "....", "...."]  # keys kept


def test_paste_with_rekey_has_no_tradeoff_note(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("paste", "quarter.px", "--into", "tiles.px:b", "--at", "0,0", "--rekey") == 0
    assert "would give those pixels new letters" not in capsys.readouterr().out


def test_copy_to_says_it_too(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "more.px").write_text(PAL + "\n@still *\n\n@frame c\nLE\nFD\n")
    assert run("frames", "more.px", "--copy-to", "tiles.px") == 0
    out = capsys.readouterr().out
    assert "frames --copy-to --rekey D,E,F,L gives them new letters instead" in out and "WARNING" not in out
    (tmp_path / "lit.px").write_text(PAL + "@variant night\nS #8fd3ff\n\n@still *\n\n@frame d\nLE\nFD\n")
    assert run("frames", "lit.px", "--copy-to", "tiles.px") == 0
    out = capsys.readouterr().out
    assert "note: frames --copy-to --rekey D,E,F,L would give those pixels new letters in tiles.px" in out


# ---------------------------------------------------------------- the PR #13 review's findings


def test_review_1_2_punctuation_or_many_keys_give_bare_rekey(tmp_path, monkeypatch, capsys):
    """A list with ',' '=' or '*' can't be run as written (--rekey splits on commas; a shell globs '*'), and more than six
    keys used to print a literal KEYS: both now offer plain --rekey, which every WARNING's key goes with."""
    monkeypatch.chdir(tmp_path)
    keys = "LE,*+="
    pal = "".join(f"{k} #{i:02x}3a44\n" for i, k in enumerate(keys, 16))
    night = "@variant night\n" + "".join(f"{k} #{i:02x}0000\n" for i, k in enumerate(keys, 16))
    (tmp_path / "d.px").write_text(pal + night + "\n@frame b\n......\n")
    (tmp_path / "s.px").write_text(pal + "@variant night\nL #103a44\n\n" + keys + "\n")  # a night of its own
    assert run("paste", "s.px", "--into", "d.px:b", "--at", "0,0") == 0
    note = next(l for l in capsys.readouterr().out.splitlines() if l.startswith("note: paste --rekey"))
    assert note.startswith("note: paste --rekey would give those pixels new letters in d.px")
    many = "abcdefg"
    pal = "".join(f"{k} #{i:02x}3a44\n" for i, k in enumerate(many, 16))
    night = "@variant night\n" + "".join(f"{k} #{i:02x}0000\n" for i, k in enumerate(many, 16))
    (tmp_path / "d2.px").write_text(pal + night + "\n@frame b\n.......\n")
    (tmp_path / "s2.px").write_text(pal + "@variant night\na #103a44\n\n" + many + "\n")
    assert run("paste", "s2.px", "--into", "d2.px:b", "--at", "0,0") == 0
    out = capsys.readouterr().out
    assert "note: paste --rekey would give those pixels new letters in d2.px" in out and "KEYS" not in out


def test_review_3_after_a_partial_rekey_the_note_says_add(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("paste", "quarter.px", "--into", "tiles.px:b", "--at", "0,0", "--rekey", "D,F") == 0
    out = capsys.readouterr().out  # PX-47: no night in quarter.px, so the one note says it
    assert "'E' 'L', take tiles.px's night colors" in out and "adding E,L to --rekey gives them new letters instead" in out
    (tmp_path / "lit.px").write_text(PAL + "@variant night\nS #8fd3ff\n\nLE\nFD\n")
    assert run("paste", "lit.px", "--into", "tiles.px:a", "--at", "0,0", "--rekey", "D,F") == 0
    out = capsys.readouterr().out
    assert ("note: adding E,L to --rekey would give those pixels new letters too in tiles.px; left off, the keys stay "
            "(a key-for-key copy) and take tiles.px's variant colors") in out


# ---------------------------------------------------------------- compose and crop into an existing file (PX-49)


def test_compose_into_an_existing_file_says_what_rekey_would_change(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0") == 0
    lines = capsys.readouterr().out.splitlines()
    warns = [l for l in lines if l.startswith("WARNING")]
    assert len(warns) == 4 and all(" compose --rekey " in w and w.endswith("gives it a key of its own") for w in warns)
    note = ("note: compose --rekey D,E,F,L would give those pixels new letters in tiles.px; left off, the keys stay (a "
            "key-for-key copy) and take tiles.px's variant colors")
    assert note in lines and lines.index(note) == lines.index(warns[-1]) + 1
    assert pxart.parse(tmp_path / "tiles.px").get("c").grid[:2] == ["LE..", "FD.."]  # keys kept


def test_crop_into_an_existing_file_says_it_too(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("crop", "quarter.px", "0,0,2,1", "-o", "tiles.px:d") == 0
    lines = capsys.readouterr().out.splitlines()
    warns = [l for l in lines if l.startswith("WARNING")]
    note = next(l for l in lines if l.startswith("note: crop --rekey "))
    assert lines.index(note) == lines.index(warns[-1]) + 1
    assert note.endswith(" would give those pixels new letters in tiles.px; left off, the keys stay (a key-for-key "
                         "copy) and take tiles.px's variant colors")
    assert note.split()[3] == "E,L"  # the cropped LE only (PX-58)


def test_crop_warns_only_for_the_keys_it_copies(tmp_path, monkeypatch, capsys):
    # PX-58: crop's variant WARNINGs come from the cropped region's pixels, not the whole source frame's
    setup(tmp_path, monkeypatch)
    assert run("crop", "quarter.px", "0,0,2,1", "-o", "tiles.px:d") == 0
    warns = [l for l in capsys.readouterr().out.splitlines() if l.startswith("WARNING")]
    assert len(warns) == 2 and any("'E'" in l for l in warns) and any("'L'" in l for l in warns)
    assert "@frame d\nLE\n" in (tmp_path / "tiles.px").read_text()


def test_compose_layer_partly_off_the_canvas_warns_only_for_what_lands(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)  # quarter.px's bottom row FD lands below a 2x1 canvas
    assert run("compose", "-o", "tiles.px:e", "--size", "2x1", "quarter.px@0,0") == 0
    out = capsys.readouterr().out
    assert "'D'" not in out and "'F'" not in out and "'L'" in out and "'E'" in out


def test_crop_rekey_of_a_key_outside_the_region_says_why(tmp_path, monkeypatch, capsys):
    # PX-58 review: --rekey D,F on a crop that doesn't copy them is no move, and the note says it may be that
    setup(tmp_path, monkeypatch)
    assert run("crop", "quarter.px", "0,0,2,1", "-o", "tiles.px:d", "--rekey", "D,F") == 0
    assert ("note: --rekey D F: no other key needed; tiles.px has them in the same colors, or no copied pixel draws "
            "them (a crop's region, a layer off the canvas, or one hidden by --under)") in capsys.readouterr().out


def test_compose_after_a_partial_rekey_says_add(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0", "--rekey", "D,F") == 0
    assert ("note: adding E,L to --rekey would give those pixels new letters too in tiles.px"
            in capsys.readouterr().out)


def test_compose_with_rekey_or_into_a_new_file_has_no_note(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0", "--rekey") == 0
    assert "would give those pixels new letters" not in capsys.readouterr().out
    assert run("compose", "-o", "fresh.px", "quarter.px@0,0", "tiles.px:a@0,0") == 0
    assert "would give those pixels new letters" not in capsys.readouterr().out


def test_several_layers_of_one_file_draw(tmp_path, monkeypatch, capsys):  # PX-49 loop: "layers 1-2 (...) draws"
    setup(tmp_path, monkeypatch)
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0", "quarter.px@2,2") == 0
    out = capsys.readouterr().out
    assert "WARNING: layers 1-2 (quarter.px) draw 'D'" in out and "draws 'D'" not in out


# ---------------------------------------------------------------- the PR #28 review's findings


def test_review_1_two_files_list_each_key_once(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "q2.px").write_text(PAL + "\nEL\n")
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0", "q2.px@0,2") == 0
    note = next(l for l in capsys.readouterr().out.splitlines() if l.startswith("note: compose --rekey"))
    assert note.startswith("note: compose --rekey D,E,F,L would give")  # not D,E,F,L,E,L
    ks = note.split()[3]
    assert run("compose", "-o", "tiles.px:e", "quarter.px@0,0", "q2.px@0,2", "--rekey", ks, "--dry-run") == 0  # runs


def test_review_2_a_file_scoped_rekey_says_the_keys_are_every_files(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "q2.px").write_text(PAL + "\nEL\n")
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0", "q2.px@0,2", "--rekey", "q2.px:E") == 0
    assert "to --rekey (for every file) would give those pixels new letters too" in capsys.readouterr().out


def test_review_9_a_dry_run_keeps_the_note(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("compose", "-o", "tiles.px:c", "quarter.px@0,0", "--dry-run") == 0
    assert "note: compose --rekey D,E,F,L would give those pixels new letters" in capsys.readouterr().out


def test_review_9_crop_after_a_partial_rekey_says_add(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("crop", "quarter.px", "0,0,2,2", "-o", "tiles.px:d", "--rekey", "D,F") == 0
    assert "note: adding E,L to --rekey would give those pixels new letters too in tiles.px" in capsys.readouterr().out


# PX-65: paste reads the keys of the region's pixels that land in the destination frame
def test_paste_region_warns_only_for_the_keys_it_copies(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    assert run("paste", "quarter.px", "--region", "0,0,2,1", "--into", "tiles.px:b", "--at", "0,0") == 0
    out = capsys.readouterr().out
    assert "SRC (quarter.px) draws, 'E' 'L', take" in out and "paste --rekey E,L gives them" in out and "'D'" not in out


def test_paste_partly_off_the_frame_warns_only_for_what_lands(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)  # tiles.px:b is 4x4; at 0,3 only quarter.px's top row LE lands
    assert run("paste", "quarter.px", "--into", "tiles.px:b", "--at", "0,3") == 0
    out = capsys.readouterr().out
    assert "'D'" not in out and "'F'" not in out and "'L'" in out and "'E'" in out


def test_paste_under_warns_only_for_what_shows(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)  # tiles.px:a is full, so nothing of quarter.px shows under it
    assert run("paste", "quarter.px", "--into", "tiles.px:a", "--at", "0,0", "--under") == 0
    out = capsys.readouterr().out
    assert "WARNING" not in out and "--rekey" not in out


def test_paste_region_imports_only_the_keys_it_copies(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    (tmp_path / "own.px").write_text("p #ff00ff\nq #00ffff\n\npq\n")
    assert run("paste", "own.px", "--region", "0,0,1,1", "--into", "tiles.px:b", "--at", "0,0") == 0
    pal = pxart.parse(tmp_path / "tiles.px").palette
    assert "p" in pal and "q" not in pal


def test_paste_rekey_of_a_key_outside_the_region_says_why(tmp_path, monkeypatch, capsys):
    # PX-65 review: --rekey D where D is in the source but outside --region is a note, not an error, as crop's is
    setup(tmp_path, monkeypatch)
    assert run("paste", "quarter.px", "--region", "0,0,2,1", "--into", "tiles.px:b", "--at", "0,0", "--rekey", "D") == 0
    assert "note: --rekey D: no copied pixel draws it" in capsys.readouterr().out


def test_paste_a_clashing_key_outside_the_region_raises_no_conflict(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "q.px").write_text("L #3a7d44\nE #2b5f8a\nD #ff0000\n\nLE\nDD\n")  # D clashes, but isn't copied
    assert run("paste", "q.px", "--region", "0,0,2,1", "--into", "tiles.px:b", "--at", "0,0") == 0
    assert "E_KEY_CONFLICT" not in capsys.readouterr().out


def test_paste_under_a_partly_empty_frame_warns_for_what_shows(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "tiles.px").write_text(TILES.replace("@frame b\n....\n", "@frame b\nLL..\n"))
    assert run("paste", "quarter.px", "--into", "tiles.px:b", "--at", "0,0", "--under") == 0
    out = capsys.readouterr().out  # row 0 of b is L L . .: quarter's L and E fall on L L, F and D on empty pixels
    assert "'D'" in out and "'F'" in out and "'L'" not in out and "'E'" not in out


def test_paste_align_reads_each_frames_offset(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "anim.px").write_text("@palette pal.px\n@anim m\n@frame m/0\nS...\n....\n@frame m/1\n....\n...S\n")
    assert run("paste", "quarter.px", "--into", "anim.px:m/0,m/1", "--at", "0,-1", "--align", "bbox") == 0
    out = capsys.readouterr().out  # bbox follows S to 3,1 in m/1, so all of quarter lands there
    assert "'D'" in out and "'F'" in out


def test_paste_region_error_names_the_source(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    from test_pxart import run_err
    assert "SRC (quarter.px)" in run_err("paste", "quarter.px", "--region", "1,2", "--into", "tiles.px:b", "--at", "0,0")


# ---------------------------------------------------------------- the PR #60 review's findings


def test_review_1_a_source_whose_night_has_another_name_keeps_its_warnings(tmp_path, monkeypatch, capsys):
    """A @variant dark of its own colors L and E: without --variant-map those colors would be lost, so WARNINGs."""
    setup(tmp_path, monkeypatch)
    (tmp_path / "dark.px").write_text(PAL + "@variant dark\nL #000000\nE #000000\n\n@still *\n\n@frame c\nLE\nFD\n")
    assert run("frames", "dark.px", "--copy-to", "tiles.px") == 0
    out = capsys.readouterr().out
    assert "has no variants" not in out and len([l for l in out.splitlines() if l.startswith("WARNING")]) == 4


def test_review_3_one_key_reads_singular(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch)
    (tmp_path / "one.px").write_text(PAL + "\nL\n")
    assert run("paste", "one.px", "--into", "tiles.px:b", "--at", "0,0") == 0
    out = capsys.readouterr().out
    assert "the key SRC (one.px) draws, 'L', takes" in out and "gives it a new letter instead" in out
    assert "leaves at its base color" in out


def test_review_4_each_note_names_the_variants_its_keys_differ_in(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "d.px").write_text("a #101010\nb #202020\n@variant dusk\na #000001\n@variant night\nb #000002\n"
                                   "\n@frame f\n..\n")
    (tmp_path / "s.px").write_text("a #101010\nb #202020\n\nab\n")
    assert run("paste", "s.px", "--into", "d.px:f", "--at", "0,0") == 0
    notes = [l for l in capsys.readouterr().out.splitlines() if "has no variants" in l]
    assert len(notes) == 2 and "'a', takes d.px's dusk colors" in notes[0] and "'b', takes d.px's night colors" in notes[1]
