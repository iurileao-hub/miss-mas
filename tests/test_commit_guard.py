"""The guard is the last thing between a real name and a public repository, so it gets real tests."""

import io
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

HOOKS = Path(__file__).parent.parent / "ops" / "hooks"


@pytest.fixture
def repo(tmp_path, monkeypatch, request):
    if "real_gitleaks" not in request.keywords:
        # gitleaks is slow to start, and only one test is about what it finds.
        (tmp_path / "bin").mkdir()
        (tmp_path / "bin" / "gitleaks").write_text("#!/bin/sh\n")
        (tmp_path / "bin" / "gitleaks").chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path / "bin"), prepend=":")

    def run(*args, ok=None):
        done = subprocess.run(["git", *args], cwd=tmp_path / "repo", capture_output=True, text=True)
        if ok is not None:
            assert (done.returncode == 0) is ok, done.stdout + done.stderr
        return done.stdout + done.stderr

    (tmp_path / "repo" / "ops").mkdir(parents=True)
    shutil.copytree(HOOKS, tmp_path / "repo" / "ops" / "hooks")
    (tmp_path / "words.txt").write_text("# people\nJoaquína Teste\n", "utf-8")
    run("init", "-q", "-b", "main", ok=True)
    run("config", "user.name", "Someone")
    run("config", "user.email", "someone@example.com")
    run("config", "core.hooksPath", "ops/hooks")
    run("config", "missmas.words", str(tmp_path / "words.txt"))
    run.folder, run.words = tmp_path / "repo", tmp_path / "words.txt"
    return run


def commit(repo, name, data, ok, message="Change something"):
    (repo.folder / name).parent.mkdir(exist_ok=True)
    (repo.folder / name).write_bytes(data)
    repo("add", "-A", ok=True)
    return repo("commit", "-m", message, ok=ok)


def test_clean_work_passes_and_media_is_fine_in_sample(repo):
    commit(repo, "a.py", b"print('hello')\n", ok=True)
    commit(repo, "sample/a.jpg", b"\xff\xd8\0\0", ok=True)


@pytest.mark.parametrize(
    "data",
    [
        b"Era a JOAQUINA teste",
        "Joaquína\n   Teste".encode(),
        "Joa\u200bquina Teste".encode(),
        "Joaquína Teste".encode("utf-16"),
        b"write to joaquina-teste@example.com",
        b"class JoaquinaTeste:",
    ],
)
def test_private_words_are_refused_however_they_are_written(repo, data):
    said = commit(repo, "a.txt", data, ok=False)
    assert "private word number 1" in said
    assert "oaqu" not in said


def test_private_words_in_the_message_and_in_file_names(repo):
    commit(repo, "a.txt", b"x", ok=False, message="For joaquina teste")
    commit(repo, "joaquina teste.txt", b"x", ok=False)
    (repo.folder / "joaquina teste.txt").unlink()
    commit(repo, "joaquina_teste.txt", b"x", ok=False)


def test_a_photo_in_sample_carries_nothing_but_the_picture(repo):
    exif = Image.Exif()
    exif[0x9C9D] = "Someone Else".encode("utf-16-le")  # The author, as Windows writes it.
    for kind in ("jpeg", "webp", "png"):
        photo = io.BytesIO()
        Image.new("RGB", (8, 8)).save(photo, kind, exif=exif)
        assert "more than the picture" in commit(repo, f"sample/a.{kind}", photo.getvalue(), ok=False)
        photo = io.BytesIO()
        Image.new("RGB", (8, 8)).save(photo, kind)
        commit(repo, f"sample/a.{kind}", photo.getvalue(), ok=True)


@pytest.mark.real_gitleaks
@pytest.mark.skipif(not shutil.which("gitleaks"), reason="needs gitleaks")
def test_media_binaries_and_secrets_are_refused(repo):
    commit(repo, "photo.JPG", b"x", ok=False)
    (repo.folder / "photo.JPG").unlink()
    commit(repo, "thing", b"a\0b", ok=False)
    (repo.folder / "thing").unlink()
    commit(repo, "s.py", b'aws_key = "AKIA' + b'Z7QW3EXAMPL5KD2V"\n', ok=False)


@pytest.mark.parametrize("content", [None, "", "# only a comment\n"])
def test_without_a_word_list_nothing_is_committed(repo, content):
    repo.words.unlink() if content is None else repo.words.write_text(content)
    commit(repo, "a.txt", b"x", ok=False)


def test_push_looks_at_every_commit_not_only_the_last(repo, tmp_path):
    subprocess.run(["git", "init", "-q", "--bare", tmp_path / "public"], check=True)
    repo("remote", "add", "origin", str(tmp_path / "public"))
    commit(repo, "a.txt", b"x", ok=True)
    repo("push", "origin", "main", ok=True)

    (repo.folder / "b.txt").write_text("Joaquina Teste")
    repo("add", "-A")
    repo("commit", "--no-verify", "-m", "Skips the guard", ok=True)
    (repo.folder / "b.txt").unlink()
    repo("add", "-A")
    repo("commit", "-m", "Removes the name", ok=True)
    assert "private word number 1" in repo("push", "origin", "main", ok=False)

    # Another remote that already has it, a branch name and a tag message are no way around.
    subprocess.run(["git", "init", "-q", "--bare", tmp_path / "private"], check=True)
    repo("push", "--no-verify", str(tmp_path / "private"), "main", ok=True)
    repo("update-ref", "refs/remotes/private/main", "main", ok=True)
    assert "private word number 1" in repo("push", "origin", "main", ok=False)
    repo("reset", "-q", "--hard", "HEAD~2", ok=True)
    repo("push", "origin", "main:refs/heads/joaquina\u00a0teste", ok=False)
    repo("tag", "-a", "v1", "-m", "For Joaquina Teste", ok=True)
    repo("push", "origin", "v1", ok=False)
    repo("push", "origin", "main", ok=True)
