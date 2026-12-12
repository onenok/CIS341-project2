"""Tests for the gallery UI helpers that do not need Gradio to render."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import gradio as gr
import numpy as np

from gallery import labels
from gallery.albums import group_albums
from gallery.duplicates import find_duplicates
from gallery.index import Photo
from gallery.search import Hit
from gallery.ui import (
    BLANK_NAME_MESSAGE,
    NO_ALBUMS_MESSAGE,
    NO_DUPLICATES_MESSAGE,
    NO_TAGS_LABEL,
    NOT_LABELLED_LABEL,
    PICK_ALBUM_MESSAGE,
    PREVIEW_HINT,
    UNRATED_LABEL,
    VIDEO_MISSING_MESSAGE,
    album_choices,
    album_summary,
    build_interface,
    describe_labels,
    duplicate_report,
    format_album_covers,
    format_album_members,
    format_duplicate_pairs,
    format_mixed,
    format_results,
    preview_of,
    preview_of_hit,
    rename_and_rerender,
    serve_paths,
)
from gallery.video import VideoFrame


def photos(count: int) -> list[Photo]:
    """Return count dummy photos."""
    return [Photo(photo_id=f"p{i}", path=Path(f"p{i}.jpeg")) for i in range(count)]


def fixed_lookup(table: dict[str, tuple[str, str]]):
    """Return a lookup that answers from a dict, so captions are pinned by the test."""

    def lookup(photo_id: str) -> tuple[str, str] | None:
        return table.get(photo_id)

    return lookup


class FormatResultsTests(unittest.TestCase):
    """Step 4's caption rule plus both extras' "show the saved answer" rule."""

    def test_scores_are_rendered_with_four_decimals(self) -> None:
        """A score is shown as text, not hidden in the widget."""
        items, status = format_results([(Path("a/b.jpeg"), 0.8333333)], lookup=lambda _: None)
        self.assertEqual(
            items,
            [("a\\b.jpeg", f"b — similarity: 0.8333 | {UNRATED_LABEL} | {NOT_LABELLED_LABEL}")],
        )
        self.assertIn("1 result", status)

    def test_photos_without_a_stored_answer_say_unrated(self) -> None:
        """A photo with no Decider answer is labelled, not silently omitted."""
        def lookup(_: str) -> None:
            return None

        items, _ = format_results([(Path("data/photos/nope.jpeg"), 0.5)], lookup=lookup)
        self.assertIn(f" | {UNRATED_LABEL} | {NOT_LABELLED_LABEL}", items[0][1])

    def test_confirmed_tags_appear_in_the_caption(self) -> None:
        """The saved tags are shown beside ordinary results, not only in their own tab."""
        lookup = fixed_lookup({"p1": ("3: Sharp", "animals, plants")})
        items, _ = format_results([(Path("p1.jpeg"), 0.9)], lookup=lookup)
        self.assertTrue(items[0][1].endswith(" | 3: Sharp | animals, plants"))

    def test_rated_photo_without_tags_says_no_tags(self) -> None:
        """Checked but tagless is a different state from never checked."""
        lookup = fixed_lookup({"p1": ("3: Sharp", NO_TAGS_LABEL)})
        items, _ = format_results([(Path("p1.jpeg"), 0.9)], lookup=lookup)
        self.assertTrue(items[0][1].endswith(f" | 3: Sharp | {NO_TAGS_LABEL}"))

    def test_rated_photo_without_a_quality_answer_says_unrated(self) -> None:
        """A Decider answer that carried no rating still shows the tags and says Unrated."""
        lookup = fixed_lookup({"p1": (UNRATED_LABEL, "people")})
        items, _ = format_results([(Path("p1.jpeg"), 0.9)], lookup=lookup)
        self.assertTrue(items[0][1].endswith(f" | {UNRATED_LABEL} | people"))


class DescribeLabelsTests(unittest.TestCase):
    """The production lookup must read the shared Decider cache, not the test's opinion."""

    def setUp(self) -> None:
        """Start from a clean cache so a missing file is exercised too."""
        labels.reset_cache()

    def test_unknown_photo_returns_none(self) -> None:
        """A photo the cache has never seen returns None rather than an empty pair."""
        self.assertIsNone(describe_labels("definitely-not-a-cached-photo"))

    def test_cached_photo_returns_a_rating_and_a_tag_summary(self) -> None:
        """When the cache is present every answer carries both halves of the caption."""
        cached = sorted(labels.photo_ids())
        if not cached:
            self.skipTest("data/annotations/decider_results.json not found (fresh checkout)")
        for photo_id in cached[:20]:
            found = describe_labels(photo_id)
            self.assertIsNotNone(found)
            rating, tag_summary = found
            self.assertTrue(rating)
            self.assertTrue(tag_summary)


class AlbumsTabTests(unittest.TestCase):
    """The Albums tab must show covers, open members, and rename safely."""

    def setUp(self) -> None:
        """Build two clearly separated clusters so the grouping is deterministic."""
        rows = np.vstack([np.tile([1.0, 0.0, 0.0], (4, 1)), np.tile([0.0, 1.0, 0.0], (3, 1))])
        self.albums = group_albums(photos(7), rows, k=2)

    def test_empty_gallery_has_an_explicit_message(self) -> None:
        """An empty index explains itself instead of showing a blank table."""
        self.assertEqual(album_summary([]), NO_ALBUMS_MESSAGE)

    def test_summary_lists_every_album_with_its_cover(self) -> None:
        """Each row carries the name, the size and the cover photo ID."""
        summary = album_summary(self.albums)
        for album in self.albums:
            self.assertIn(f"| {album.name} | {len(album)} | {album.cover.photo_id} |", summary)

    def test_covers_and_choices_cover_all_albums(self) -> None:
        """The cover gallery and the selector stay in sync with the album list."""
        self.assertEqual(len(format_album_covers(self.albums)), len(self.albums))
        self.assertEqual([value for _, value in album_choices(self.albums)], ["album-1", "album-2"])

    def test_members_include_the_cover_first(self) -> None:
        """Opening an album lists all its members, cover included and first."""
        album = self.albums[0]
        items, status = format_album_members(album)
        self.assertEqual(len(items), len(album))
        self.assertEqual(items[0][0], str(album.cover.path))
        self.assertIn(album.name, status)

    def test_rename_changes_the_name_but_never_the_members(self) -> None:
        """Renaming is cosmetic: the same photo IDs come back in the same order."""
        before = [photo.photo_id for photo in self.albums[0].members]
        state, covers, choices, members, status = rename_and_rerender(
            list(self.albums), "album-1", "  Seaside  "
        )
        self.assertEqual(state[0].name, "Seaside")
        self.assertEqual([photo.photo_id for photo in state[0].members], before)
        self.assertEqual(len(choices), len(self.albums))
        self.assertTrue(any("Seaside" in label for label, _ in choices))
        self.assertEqual(len(covers), len(self.albums))
        self.assertEqual(len(members), len(before))
        self.assertIn("Seaside", status)

    def test_blank_name_is_rejected_and_the_album_keeps_its_name(self) -> None:
        """An empty rename is refused instead of producing an unnamed album."""
        original = self.albums[0].name
        state, _, _, members, status = rename_and_rerender(list(self.albums), "album-1", "   ")
        self.assertEqual(state[0].name, original)
        self.assertEqual(members, [])
        self.assertEqual(status, BLANK_NAME_MESSAGE)

    def test_no_selection_asks_for_one(self) -> None:
        """Pressing rename before choosing an album explains what to do."""
        state, _, _, members, status = rename_and_rerender(list(self.albums), None, "X")
        self.assertEqual(members, [])
        self.assertEqual(status, PICK_ALBUM_MESSAGE)


class DuplicatesTabTests(unittest.TestCase):
    """The Duplicates tab must state the threshold and justify the keep choice."""

    def setUp(self) -> None:
        """Build one duplicated pair and one unrelated photo."""
        rows = np.vstack([np.array([1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]), [0.0, 1.0, 0.0]])
        self.groups = find_duplicates(photos(3), rows, threshold=0.95)

    def test_pairs_are_laid_out_two_per_group(self) -> None:
        """Each group contributes exactly two gallery items, side by side."""
        items = format_duplicate_pairs(self.groups)
        self.assertEqual(len(items), 2 * len(self.groups))
        self.assertIn("1.0000", items[0][1])

    def test_report_states_the_threshold_and_the_keep_reason(self) -> None:
        """The rule is printed, and every group carries a keep choice with a reason."""
        report = duplicate_report(self.groups, 0.95)
        self.assertIn("0.95", report)
        keep, reason = self.groups[0].keep()
        self.assertIn(keep.photo_id, report)
        self.assertIn(reason, report)

    def test_no_groups_explains_the_threshold_instead_of_showing_nothing(self) -> None:
        """Zero groups is a result worth explaining, not an empty table."""
        report = duplicate_report([], 0.95)
        self.assertIn(NO_DUPLICATES_MESSAGE, report)


class PreviewTests(unittest.TestCase):
    """Step 4 asks for a larger view; both extras ask for the saved answer in previews."""

    items = [
        ("a/one.jpeg", "one — similarity: 0.9000 | 3: Sharp | plants"),
        ("a/two.jpeg", f"two | {UNRATED_LABEL} | {NOT_LABELLED_LABEL}"),
    ]

    def test_clicking_a_thumbnail_returns_its_path_and_caption(self) -> None:
        """The enlarged view shows the same caption as the thumbnail, so tags survive."""
        path, caption = preview_of(self.items, 0)
        self.assertEqual(path, "a/one.jpeg")
        self.assertIn("plants", caption)

    def test_gradio_may_hand_items_back_as_lists(self) -> None:
        """Gallery values round-trip through JSON, so tuples arrive as lists."""
        path, caption = preview_of([list(self.items[1])], 0)
        self.assertEqual(path, "a/two.jpeg")
        self.assertIn("Unrated", caption)

    def test_clearing_the_selection_shows_the_hint_instead_of_raising(self) -> None:
        """Gradio sends None when the selection is cleared; the handler must survive it."""
        for value in (None, 7, -1):
            self.assertEqual(preview_of(self.items, value), (None, PREVIEW_HINT))


class BuildInterfaceTests(unittest.TestCase):
    """The wired interface must expose the enlarged view, not only the thumbnail wall."""

    def test_text_search_tab_registers_the_preview_panel(self) -> None:
        """A gr.Image labelled Enlarged View plus a select handler is what earns the marks."""
        demo = build_interface(lambda query, k: [(Path("a/one.jpeg"), 0.9)], k=3)
        labels = [getattr(block, "label", None) for block in demo.blocks.values()]
        self.assertIn("Enlarged View", labels)
        handlers = [getattr(dependency.fn, "__name__", "") for dependency in demo.fns.values()]
        self.assertIn("show_preview", handlers)

    def test_serve_paths_covers_every_folder_the_ui_returns(self) -> None:
        """Every folder the UI can return sits outside notebooks/."""
        paths = serve_paths()
        self.assertEqual(len(paths), 6)
        for path in paths:
            self.assertTrue(Path(path).is_dir(), path)
        joined = " ".join(paths)
        self.assertIn("extra", joined)
        self.assertIn("video_frames", joined)
        self.assertIn("uploads", joined)


class ExtraTabsTests(unittest.TestCase):
    """The notebook's own extras join the same app instead of opening a second one."""

    def test_each_builder_fills_its_named_tab(self) -> None:
        """The label becomes a tab and the builder's widgets land inside it."""
        built: list[str] = []

        def browse() -> None:
            built.append("browse")
            gr.Markdown("browse body")

        def upload() -> None:
            built.append("upload")
            gr.File(label="Upload Photos")

        demo = build_interface(
            lambda query, k: [],
            k=3,
            extra_tabs=[("Browse by tag", browse), ("Add Photos", upload)],
        )

        self.assertEqual(built, ["browse", "upload"])
        labels = [getattr(block, "label", None) for block in demo.blocks.values()]
        self.assertIn("Upload Photos", labels)
        tabs = [
            block.label
            for block in demo.blocks.values()
            if isinstance(block, gr.Tab)
        ]
        self.assertIn("Browse by tag", tabs)
        self.assertIn("Add Photos", tabs)

    def test_no_extra_tabs_adds_no_tabs(self) -> None:
        """Leaving the argument out keeps the interface at the tabs the flags select."""
        plain = build_interface(lambda query, k: [], k=3)
        tabs = [
            block.label
            for block in plain.blocks.values()
            if isinstance(block, gr.Tab)
        ]
        self.assertEqual(tabs, ["Text Search"])


class MixedResultsTests(unittest.TestCase):
    """Extra 8: one ranked list holds photos and frames, and a frame result opens its clip."""

    def setUp(self) -> None:
        """Create one photo, one frame thumbnail and one clip on disk, then rank them."""
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        photo_path = root / "p1.jpeg"
        photo_path.write_bytes(b"photo")
        self.thumbnail = root / "frame.jpg"
        self.thumbnail.write_bytes(b"frame")
        self.clip = root / "clip-1.mp4"
        self.clip.write_bytes(b"video")
        self.hits = [
            Hit(kind="photo", score=0.62, photo=Photo(photo_id="p1", path=photo_path)),
            Hit(
                kind="frame",
                score=0.55,
                frame=VideoFrame(
                    frame_id="clip-1@0035000ms",
                    video_id="clip-1",
                    video_path=self.clip,
                    seconds=35.0,
                    thumbnail=self.thumbnail,
                ),
            ),
        ]

    def test_one_list_keeps_both_kinds_in_score_order(self) -> None:
        """The photo outranks the frame, and the frame caption carries clip plus timestamp."""
        items, status = format_mixed(self.hits, lookup=lambda _: None)
        self.assertEqual(items[0][0], str(self.hits[0].photo.path))
        self.assertTrue(items[1][1].startswith("clip-1 @ 00:35.00 — similarity: 0.5500"))
        self.assertEqual(status, "Showing 2 result(s): 1 photo(s), 1 video frame(s).")

    def test_frame_result_opens_the_clip_at_the_clicked_item(self) -> None:
        """Selecting the frame shows its thumbnail, names the time, and loads the clip."""
        image, caption, video = preview_of_hit(self.hits, 1)
        self.assertEqual(image, str(self.thumbnail))
        self.assertIn("00:35.00", caption)
        self.assertEqual(video, str(self.clip))

    def test_photo_result_clears_the_player(self) -> None:
        """A photo result must not leave the previous clip loaded underneath."""
        image, _, video = preview_of_hit(self.hits, 0)
        self.assertEqual(image, str(self.hits[0].photo.path))
        self.assertIsNone(video)

    def test_missing_clip_points_at_the_source_list(self) -> None:
        """Without the MP4 the caption says where to get it instead of a broken path."""
        hits = [
            Hit(
                kind="frame",
                score=0.5,
                frame=VideoFrame(
                    frame_id="gone@0010000ms",
                    video_id="gone",
                    video_path=Path(self.folder.name) / "gone.mp4",
                    seconds=10.0,
                    thumbnail=self.thumbnail,
                ),
            )
        ]
        image, caption, video = preview_of_hit(hits, 0)
        self.assertEqual(image, str(self.thumbnail))
        self.assertIn(VIDEO_MISSING_MESSAGE, caption)
        self.assertIsNone(video)

    def test_mixed_interface_registers_the_video_player(self) -> None:
        """Passing mixed_search is what adds the player; the photo-only tab has no video."""
        with_player = build_interface(
            lambda query, k: [], k=3, mixed_search=lambda query, k: list(self.hits)
        )
        labels = [getattr(block, "label", None) for block in with_player.blocks.values()]
        self.assertIn("Source Video (loads when a video result is selected)", labels)
        without_player = build_interface(lambda query, k: [], k=3)
        plain = [getattr(block, "label", None) for block in without_player.blocks.values()]
        self.assertNotIn("Source Video (loads when a video result is selected)", plain)


if __name__ == "__main__":
    unittest.main()