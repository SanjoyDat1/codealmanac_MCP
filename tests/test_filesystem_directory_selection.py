from pathlib import Path

from codealmanac.integrations.sources.filesystem.selection import (
    FilesystemDirectoryCandidate,
    directory_selection_group,
    filename_role_rank,
    is_test_path,
    ranked_directory_candidates,
)


def test_directory_selection_interleaves_groups_before_second_file():
    root = Path("/repo/src")
    candidates = (
        candidate(root, "alpha/a.py"),
        candidate(root, "alpha/b.py"),
        candidate(root, "alpha/c.py"),
        candidate(root, "beta/service.py"),
        candidate(root, "gamma/adapter.py"),
    )

    ranked = ranked_directory_candidates(candidates)

    assert tuple(item.display_path for item in ranked[:3]) == (
        "src/beta/service.py",
        "src/gamma/adapter.py",
        "src/alpha/a.py",
    )


def test_directory_selection_group_uses_two_directory_levels():
    root = Path("/repo/src/codealmanac")

    assert directory_selection_group(root / "app.py", root) == "app.py"
    assert directory_selection_group(root / "cli/main.py", root) == "cli"
    assert (
        directory_selection_group(root / "services/sources/service.py", root)
        == "services/sources"
    )


def test_directory_selection_ranks_tests_below_ordinary_above_low_value():
    root = Path("/repo/src")
    candidates = (
        candidate(root, "pkg/__init__.py"),
        candidate(root, "pkg/test_util.py"),
        candidate(root, "pkg/util.py"),
        candidate(root, "pkg/service.py"),
        candidate(root, "pkg/util.test.ts"),
    )

    ranked = ranked_directory_candidates(candidates)

    assert tuple(item.display_path for item in ranked) == (
        "src/pkg/service.py",
        "src/pkg/util.py",
        "src/pkg/test_util.py",
        "src/pkg/util.test.ts",
        "src/pkg/__init__.py",
    )


def test_directory_selection_demotes_files_under_test_path_segments():
    root = Path("/repo")
    candidates = (
        candidate(root, "src/helpers.py", display_prefix=""),
        candidate(root, "tests/helpers.py", display_prefix=""),
        candidate(root, "__tests__/helpers.js", display_prefix=""),
        candidate(root, "lib/test/helpers.py", display_prefix=""),
    )

    ranked = ranked_directory_candidates(candidates)

    assert ranked[0].display_path == "src/helpers.py"
    assert {item.display_path for item in ranked[1:]} == {
        "tests/helpers.py",
        "__tests__/helpers.js",
        "lib/test/helpers.py",
    }


def test_filename_role_rank_tiers():
    assert filename_role_rank(Path("service.py")) == 0
    assert filename_role_rank(Path("models.py")) == 1
    assert filename_role_rank(Path("util.py")) == 2
    assert filename_role_rank(Path("test_util.py")) == 3
    assert filename_role_rank(Path("__init__.py")) == 4


def test_is_test_path_name_heuristics():
    assert is_test_path(Path("test_foo.py"))
    assert is_test_path(Path("foo_test.go"))
    assert is_test_path(Path("foo_tests.rs"))
    assert is_test_path(Path("foo_spec.rb"))
    assert is_test_path(Path("foo.test.ts"))
    assert is_test_path(Path("bar.spec.tsx"))
    assert is_test_path(Path("conftest.py"))
    assert is_test_path(Path("FooTest.java"))
    assert is_test_path(Path("TestFoo.java"))
    assert is_test_path(Path("FooTests.java"))


def test_is_test_path_rejects_near_misses():
    assert not is_test_path(Path("contest.py"))
    assert not is_test_path(Path("testing_utils.py"))
    assert not is_test_path(Path("testdata.json"))
    assert not is_test_path(Path("Contest.java"))
    assert not is_test_path(
        Path("/Users/dev/tests/myrepo/src/service.py"),
        display_path="src/service.py",
    )
    # Fallback uses basename only — absolute parents named tests must not demote.
    assert not is_test_path(Path("/Users/dev/tests/myrepo/src/helpers.py"))
    assert not is_test_path(
        Path("/abs/helpers.py"),
        display_path="testing/helpers.py",
    )
    assert not is_test_path(
        Path("/abs/helpers.py"),
        display_path="testdata/helpers.py",
    )


def test_is_test_path_uses_display_path_segments():
    assert is_test_path(Path("/abs/helpers.py"), display_path="tests/helpers.py")
    assert is_test_path(Path("/abs/helpers.py"), display_path="test/helpers.py")
    assert is_test_path(
        Path("/abs/helpers.js"),
        display_path="pkg/__tests__/helpers.js",
    )
    assert is_test_path(Path("/abs/helpers.py"), display_path="pkg/Tests/helpers.py")
    assert not is_test_path(Path("/abs/helpers.py"), display_path="src/helpers.py")


def test_filename_role_rank_ignores_absolute_tests_parent_when_display_path_ordinary():
    absolute = Path("/Users/dev/tests/myrepo/src/helpers.py")
    assert filename_role_rank(absolute, "src/helpers.py") == 2
    assert filename_role_rank(absolute) == 2
    # display_path() may fall back to an absolute str(path) outside cwd.
    assert filename_role_rank(absolute, str(absolute)) == 2
    assert not is_test_path(absolute, display_path=str(absolute))


def test_role_filenames_under_test_trees_use_test_tier():
    assert (
        filename_role_rank(Path("/repo/tests/service.py"), "tests/service.py") == 3
    )
    assert filename_role_rank(Path("/repo/tests/models.py"), "tests/models.py") == 3
    assert (
        filename_role_rank(Path("/repo/tests/__init__.py"), "tests/__init__.py") == 4
    )


def test_primary_role_still_outranks_test_files_in_same_group():
    root = Path("/repo/src")
    candidates = (
        candidate(root, "pkg/test_service.py"),
        candidate(root, "pkg/adapter.py"),
    )

    ranked = ranked_directory_candidates(candidates)

    assert tuple(item.display_path for item in ranked) == (
        "src/pkg/adapter.py",
        "src/pkg/test_service.py",
    )


def test_directory_selection_demotes_role_files_under_tests_group():
    root = Path("/repo")
    candidates = (
        candidate(root, "src/util.py", display_prefix=""),
        candidate(root, "tests/service.py", display_prefix=""),
    )

    ranked = ranked_directory_candidates(candidates)

    assert tuple(item.display_path for item in ranked) == (
        "src/util.py",
        "tests/service.py",
    )


def candidate(
    root: Path,
    relative_path: str,
    *,
    display_prefix: str = "src/",
) -> FilesystemDirectoryCandidate:
    path = root / relative_path
    return FilesystemDirectoryCandidate(
        path=path,
        display_path=f"{display_prefix}{relative_path}",
        selection_group=directory_selection_group(path, root),
    )
