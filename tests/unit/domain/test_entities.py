from datetime import UTC, date, datetime

import pytest

from domain import (
    AnkiCandidate,
    DialogueTurn,
    DomainError,
    DuplicateSessionError,
    InvalidAudioExtensionError,
    InvalidSessionIdError,
    InvalidShadowingScoreError,
    ProgressEntry,
    RecallNote,
    SessionId,
    SessionNotFoundError,
    StudySession,
)

pytestmark = pytest.mark.unit


def _make_turn(
    order: int = 1,
    *,
    start_sec: float | None = None,
    end_sec: float | None = None,
    voice_profile: str | None = "warm-narrator",
) -> DialogueTurn:
    return DialogueTurn(
        order=order,
        speaker="Alex",
        tone_emotion="friendly",
        pace="natural",
        text="I'd like to grab a coffee before the standup.",
        slash_reading="I'd like to grab a coffee / before the standup.",
        cloze_text="I'd like to {{c1::grab a coffee}} before the standup.",
        voice_profile=voice_profile,
        start_sec=start_sec,
        end_sec=end_sec,
    )


def _make_session(
    *,
    turns: tuple[DialogueTurn, ...] | None = None,
    anki_candidates: tuple[AnkiCandidate, ...] = (),
    topic: str = "Coffee shop small talk",
) -> StudySession:
    return StudySession(
        session_id=SessionId("2026-W52-D01"),
        topic=topic,
        target_level="B2",
        noticing_focus="Phrasal verbs with grab",
        turns=(_make_turn(),) if turns is None else turns,
        speaking_prompt="Order a drink and ask about wait time.",
        writing_prompt="Summarize the conversation in 3 sentences.",
        wcf_focus="Articles and prepositions",
        anki_candidates=anki_candidates,
        has_audio=False,
        created_at=datetime(2026, 12, 23, 12, 0, tzinfo=UTC),
    )


class TestSessionId:
    @pytest.mark.parametrize(
        "raw",
        [
            "2026-W52-D01",
            "2026-12-23",
            "coffee-shop-01",
            "daily_session_2",
            "a",
            "A" * 64,
        ],
    )
    def test_accepts_valid_session_ids(self, raw: str) -> None:
        session_id = SessionId.from_string(raw)
        assert session_id.value == raw
        assert str(session_id) == raw

    def test_generates_unique_valid_random_session_ids(self) -> None:
        import uuid

        first = SessionId.generate()
        second = SessionId.generate()
        assert first != second
        assert uuid.UUID(first.value).version == 4
        assert uuid.UUID(second.value).version == 4

    @pytest.mark.parametrize(
        "raw",
        [
            "",
            "   ",
            " 2026-W52-D01",
            "2026-W52-D01 ",
            "../secret",
            "../../etc/passwd",
            "2026-W52-D01/content.json",
            "2026-W52-D01\\content.json",
            ".hidden",
            "..hidden",
            "foo.bar",
            "-leading-hyphen",
            "_leading_underscore",
            "has space",
            "bad\x00byte",
            "cafe\u0301",
            "A" * 65,
        ],
    )
    def test_rejects_invalid_and_path_traversal_session_ids(self, raw: str) -> None:
        with pytest.raises(InvalidSessionIdError) as exc_info:
            SessionId(raw)
        assert exc_info.value.value == raw
        assert isinstance(exc_info.value, DomainError)


class TestDialogueTurn:
    def test_normalizes_whitespace_and_blank_voice_profile(self) -> None:
        turn = DialogueTurn(
            order=1,
            speaker="  Alex  ",
            tone_emotion=" calm ",
            pace=" slow ",
            text="  Hello there. ",
            slash_reading=" Hello / there. ",
            cloze_text=" {{c1::Hello}} there. ",
            voice_profile="   ",
            start_sec=0.0,
            end_sec=2.5,
        )
        assert turn.speaker == "Alex"
        assert turn.tone_emotion == "calm"
        assert turn.pace == "slow"
        assert turn.text == "Hello there."
        assert turn.slash_reading == "Hello / there."
        assert turn.cloze_text == "{{c1::Hello}} there."
        assert turn.voice_profile is None

    @pytest.mark.parametrize("bad_order", [0, -1, True, False])
    def test_rejects_non_positive_or_bool_order(self, bad_order: int) -> None:
        with pytest.raises(ValueError, match="turn order"):
            _make_turn(order=bad_order)

    @pytest.mark.parametrize(
        "field",
        ["speaker", "tone_emotion", "pace", "text", "slash_reading", "cloze_text"],
    )
    def test_rejects_blank_required_fields(self, field: str) -> None:
        kwargs: dict[str, object] = {
            "order": 1,
            "speaker": "Alex",
            "tone_emotion": "neutral",
            "pace": "natural",
            "text": "Hi",
            "slash_reading": "Hi",
            "cloze_text": "{{c1::Hi}}",
        }
        kwargs[field] = "   "
        with pytest.raises(ValueError, match=field):
            DialogueTurn(**kwargs)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        ("start_sec", "end_sec"),
        [
            (-0.1, 1.0),
            (0.0, -1.0),
            (float("nan"), 1.0),
            (0.0, float("inf")),
            (3.0, 2.0),
            (True, 2.0),
        ],
    )
    def test_rejects_invalid_timestamps(
        self,
        start_sec: float | None,
        end_sec: float | None,
    ) -> None:
        with pytest.raises(ValueError):
            _make_turn(start_sec=start_sec, end_sec=end_sec)

    def test_allows_equal_start_and_end_timestamps(self) -> None:
        turn = _make_turn(start_sec=1.5, end_sec=1.5)
        assert turn.start_sec == 1.5
        assert turn.end_sec == 1.5


class TestAnkiCandidate:
    def test_strips_fields_and_accepts_optional_synonyms_and_turn_order(self) -> None:
        candidate = AnkiCandidate(
            front_sentence="  Let's <b>wrap up</b> now. ",
            target_chunk=" wrap up ",
            pronunciation_ipa=" <b>/ræp ʌp/</b> ",
            synonyms=" finish, conclude ",
            usage_explanation=" Signals ending a meeting or activity. ",
            audio_turn_order=2,
        )
        assert candidate.front_sentence == "Let's <b>wrap up</b> now."
        assert candidate.target_chunk == "wrap up"
        assert candidate.pronunciation_ipa == "<b>/ræp ʌp/</b>"
        assert candidate.synonyms == "finish, conclude"
        assert candidate.usage_explanation == "Signals ending a meeting or activity."
        assert candidate.audio_turn_order == 2

    def test_allows_empty_synonyms_and_omitted_turn_order(self) -> None:
        candidate = AnkiCandidate(
            front_sentence="That works, <b>as long as</b> we finish today.",
            target_chunk="as long as",
            pronunciation_ipa="<b>/æz lɔːŋ æz/</b>",
            usage_explanation="Sets a practical condition in a softer tone.",
        )
        assert candidate.synonyms == ""
        assert candidate.audio_turn_order is None

    @pytest.mark.parametrize("bad_order", [0, -3, True])
    def test_rejects_invalid_audio_turn_order(self, bad_order: int) -> None:
        with pytest.raises(ValueError, match="audio_turn_order"):
            AnkiCandidate(
                front_sentence="Let's <b>wrap up</b> now.",
                target_chunk="wrap up",
                pronunciation_ipa="<b>/ræp ʌp/</b>",
                usage_explanation="Signals ending a meeting.",
                audio_turn_order=bad_order,
            )

    @pytest.mark.parametrize(
        "field",
        [
            "front_sentence",
            "target_chunk",
            "pronunciation_ipa",
            "usage_explanation",
        ],
    )
    def test_rejects_blank_required_fields(self, field: str) -> None:
        kwargs: dict[str, object] = {
            "front_sentence": "Let's <b>wrap up</b>.",
            "target_chunk": "wrap up",
            "pronunciation_ipa": "<b>/ræp ʌp/</b>",
            "usage_explanation": "Finish a meeting.",
        }
        kwargs[field] = "  "
        with pytest.raises(ValueError, match=field):
            AnkiCandidate(**kwargs)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        "bad_front",
        [
            "Let's {{c1::wrap up}} now.",
            "Let's wrap up now.",
            "Let's <b></b> wrap up now.",
            "Let's <b>wrap</b> <b>up</b> now.",
        ],
    )
    def test_rejects_cloze_and_invalid_bold_front_sentence(
        self, bad_front: str
    ) -> None:
        with pytest.raises(ValueError, match="front_sentence"):
            AnkiCandidate(
                front_sentence=bad_front,
                target_chunk="wrap up",
                pronunciation_ipa="<b>/ræp ʌp/</b>",
                usage_explanation="Finish a meeting.",
            )

    @pytest.mark.parametrize(
        "bad_ipa",
        [
            "/ræp ʌp/",
            "<b>ræp ʌp</b>",
            "<b>//</b>",
            "<b>/   /</b>",
            "<b>/a/b/</b>",
        ],
    )
    def test_rejects_invalid_pronunciation_ipa(self, bad_ipa: str) -> None:
        with pytest.raises(ValueError, match="pronunciation_ipa"):
            AnkiCandidate(
                front_sentence="Let's <b>wrap up</b> now.",
                target_chunk="wrap up",
                pronunciation_ipa=bad_ipa,
                usage_explanation="Finish a meeting.",
            )

    @pytest.mark.parametrize(
        "field",
        [
            "front_sentence",
            "target_chunk",
            "pronunciation_ipa",
            "synonyms",
            "usage_explanation",
        ],
    )
    @pytest.mark.parametrize("bad_char", ["\t", "\n", "\r"])
    def test_rejects_tsv_unsafe_characters(self, field: str, bad_char: str) -> None:
        kwargs: dict[str, object] = {
            "front_sentence": "Let's <b>wrap up</b>.",
            "target_chunk": "wrap up",
            "pronunciation_ipa": "<b>/ræp ʌp/</b>",
            "synonyms": "finish",
            "usage_explanation": "Finish a meeting.",
        }
        kwargs[field] = f"{kwargs[field]}{bad_char}extra"
        with pytest.raises(ValueError, match=field):
            AnkiCandidate(**kwargs)  # type: ignore[arg-type]


class TestStudySession:
    def test_creates_valid_session_and_toggles_audio(self) -> None:
        turn = _make_turn(order=1)
        candidate = AnkiCandidate(
            front_sentence="I'd like to <b>grab a coffee</b>.",
            target_chunk="grab a coffee",
            pronunciation_ipa="<b>/ɡræb ə ˈkɔːfi/</b>",
            synonyms="get a coffee",
            usage_explanation="Casual way to suggest buying coffee quickly.",
            audio_turn_order=1,
        )
        session = _make_session(
            topic="  Morning coffee  ",
            turns=(turn,),
            anki_candidates=(candidate,),
        )
        assert session.topic == "Morning coffee"
        assert session.anki_candidates == (candidate,)
        assert session.has_audio is False
        with_audio = session.with_audio(True)
        assert with_audio.has_audio is True
        assert session.has_audio is False

    def test_rejects_empty_turns(self) -> None:
        with pytest.raises(ValueError, match="turns"):
            _make_session(turns=())

    def test_rejects_empty_topic(self) -> None:
        with pytest.raises(ValueError, match="topic"):
            _make_session(topic="   ")

    def test_rejects_duplicate_turn_orders(self) -> None:
        with pytest.raises(ValueError, match="Duplicate dialogue turn order: 1"):
            _make_session(turns=(_make_turn(order=1), _make_turn(order=1)))

    def test_rejects_unknown_anki_audio_turn_order(self) -> None:
        candidate = AnkiCandidate(
            front_sentence="I'd like to <b>grab a coffee</b>.",
            target_chunk="grab a coffee",
            pronunciation_ipa="<b>/ɡræb ə ˈkɔːfi/</b>",
            usage_explanation="Casual way to suggest buying coffee quickly.",
            audio_turn_order=9,
        )
        with pytest.raises(ValueError, match="unknown audio_turn_order: 9"):
            _make_session(turns=(_make_turn(order=1),), anki_candidates=(candidate,))

    @pytest.mark.parametrize(
        "field",
        [
            "topic",
            "target_level",
            "noticing_focus",
            "speaking_prompt",
            "writing_prompt",
            "wcf_focus",
        ],
    )
    def test_rejects_blank_required_text_fields(self, field: str) -> None:
        kwargs: dict[str, object] = {
            "session_id": SessionId("2026-W52-D01"),
            "topic": "Topic",
            "target_level": "B2",
            "noticing_focus": "Focus",
            "turns": (_make_turn(),),
            "speaking_prompt": "Speak",
            "writing_prompt": "Write",
            "wcf_focus": "WCF",
        }
        kwargs[field] = ""
        with pytest.raises(ValueError, match=field):
            StudySession(**kwargs)  # type: ignore[arg-type]


class TestRecallNote:
    def test_normalizes_crlf_line_endings(self) -> None:
        note = RecallNote(
            session_id=SessionId("2026-W52-D01"),
            content="Line 1\r\nLine 2\rLine 3",
        )
        assert note.content == "Line 1\nLine 2\nLine 3"


class TestProgressEntry:
    @pytest.mark.parametrize("score", [0, 50, 82.5, 100])
    def test_accepts_valid_shadowing_scores(self, score: int | float) -> None:
        entry = ProgressEntry(
            date=date(2026, 12, 23),
            session_id=SessionId("2026-W52-D01"),
            topic="  Standup update  ",
            structures_seen="  I'm wrapping up... ",
            shadowing_pct=score,
        )
        assert entry.topic == "Standup update"
        assert entry.structures_seen == "I'm wrapping up..."
        assert entry.shadowing_pct == score

    @pytest.mark.parametrize(
        "bad_score",
        [-1, -0.01, 100.01, 150, float("nan"), float("inf"), float("-inf"), True],
    )
    def test_rejects_invalid_shadowing_scores(self, bad_score: int | float) -> None:
        with pytest.raises(InvalidShadowingScoreError) as exc_info:
            ProgressEntry(
                date=date(2026, 12, 23),
                session_id=SessionId("2026-W52-D01"),
                topic="Standup update",
                shadowing_pct=bad_score,
            )
        assert isinstance(exc_info.value, DomainError)

    def test_rejects_empty_topic(self) -> None:
        with pytest.raises(ValueError, match="topic"):
            ProgressEntry(
                date=date(2026, 12, 23),
                session_id=SessionId("2026-W52-D01"),
                topic="   ",
                shadowing_pct=75,
            )


class TestDomainErrors:
    def test_error_messages_carry_context(self) -> None:
        dup = DuplicateSessionError("2026-W52-D01")
        assert dup.session_id == "2026-W52-D01"
        assert "2026-W52-D01" in str(dup)

        missing = SessionNotFoundError("2026-W52-D99")
        assert missing.session_id == "2026-W52-D99"
        assert "2026-W52-D99" in str(missing)

        bad_ext = InvalidAudioExtensionError(".ogg", (".mp3", ".wav", ".m4a"))
        assert bad_ext.extension == ".ogg"
        assert ".mp3" in str(bad_ext)
