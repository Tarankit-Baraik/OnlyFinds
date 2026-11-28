import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SH = shutil.which("sh")
CLAUDE_TRAILER = "feat: x\n\nCo-Authored-By: Claude <noreply@anthropic.com>\n"


def run_hook(tmp_path, message):
    msg = tmp_path / "MSG"
    msg.write_text(message, encoding="utf-8")
    return subprocess.run([SH, str(ROOT / "scripts/hooks/commit-msg"), str(msg)], capture_output=True)


def test_sh_available():
    assert SH, "sh not found on PATH; git hooks need it"


def test_hook_rejects_claude_coauthor(tmp_path):
    assert run_hook(tmp_path, CLAUDE_TRAILER).returncode == 1
    assert run_hook(tmp_path, "fix: y\n\nco-authored-by: Bot <x@ANTHROPIC.com>\n").returncode == 1


def test_hook_accepts_clean_and_human_coauthor(tmp_path):
    assert run_hook(tmp_path, "feat: clean message\n").returncode == 0
    assert run_hook(tmp_path, "feat: z\n\nCo-Authored-By: Jane Doe <jane@example.com>\n").returncode == 0


def test_check_commits_flags_bad_history(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                              cwd=tmp_path, capture_output=True, check=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "feat: ok")
    check = [SH, str(ROOT / "scripts/check_commits.sh"), "HEAD"]
    assert subprocess.run(check, cwd=tmp_path, capture_output=True).returncode == 0
    git("commit", "-q", "--allow-empty", "--no-verify", "-m", CLAUDE_TRAILER)
    assert subprocess.run(check, cwd=tmp_path, capture_output=True).returncode == 1
    assert subprocess.run([SH, str(ROOT / "scripts/check_commits.sh"), "nope"],
                          cwd=tmp_path, capture_output=True).returncode != 0
