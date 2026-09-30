from dataclasses import replace

import mne
import pytest

from neurosignal_lab.domain import IngestionError, ReadLimits
from neurosignal_lab.ingestion.edf import inspect_edf


def codes(metadata):
    return {finding.code for finding in metadata.findings}


def test_edf_plus_metadata_order_units_and_actual_calibration(edf_factory):
    path = edf_factory(labels=("EEG C4", "C3"))
    before = path.read_bytes()
    metadata = inspect_edf(path)
    assert metadata.format == "EDF+C"
    assert [c.original_label for c in metadata.channels] == ["EEG C4", "C3"]
    assert metadata.channels[0].channel_type == "eeg"
    assert metadata.channels[1].channel_type is None
    assert metadata.reader_channel_types == ("eeg", "eeg")
    assert all(c.sampling_hz == 160 and c.sample_count == 480 for c in metadata.channels)
    assert all(c.volts_per_physical_unit == 1e-6 for c in metadata.channels)
    assert metadata.duration_seconds == 3
    assert metadata.reader_sample_count == 480
    assert metadata.reference is metadata.montage is metadata.timezone is None
    assert metadata.start_date_text == "01.01.24"
    assert [(a.onset_seconds, a.duration_seconds, a.description) for a in metadata.annotations] == [
        (0, 1, "T0"), (1, 1, "T1"), (2, 1, "T2")]
    with mne.io.read_raw_edf(path, preload=False, verbose="ERROR") as raw:
        assert raw.get_data(picks=[0], start=0, stop=3)[0].tolist() == pytest.approx([-100e-6, 0, 100e-6])
    assert path.read_bytes() == before


def test_plain_edf_without_annotations(edf_factory):
    metadata = inspect_edf(edf_factory(plus=False))
    assert metadata.format == "EDF"
    assert not metadata.annotations


def test_mixed_sampling_preserves_source_rates_and_reader_grid(edf_factory):
    metadata = inspect_edf(edf_factory(rates=[160, 80]))
    assert [c.sampling_hz for c in metadata.channels] == [160, 80]
    assert [c.sample_count for c in metadata.channels] == [480, 240]
    assert metadata.reader_sampling_hz == 160
    assert metadata.estimated_decoded_bytes == 480 * 2 * 8
    assert "mixed_sampling" in codes(metadata)


def test_unknown_units_and_duplicate_labels_remain_visible(edf_factory):
    path = edf_factory(labels=("C3", "C3"), units=["?", "uV"])
    metadata = inspect_edf(path)
    assert metadata.channels[0].volts_per_physical_unit is None
    assert metadata.channels[0].physical_unit == "?"
    assert [c.original_label for c in metadata.channels] == ["C3", "C3"]
    assert {"unknown_units", "duplicate_labels"} <= codes(metadata)
    reader_warnings = [f.message for f in metadata.findings if f.code == "reader_warning"]
    assert any("not unique" in message for message in reader_warnings)
    assert all(str(path.parent) not in finding.message for finding in metadata.findings)


def test_source_annotations_are_not_sorted_clipped_or_given_invented_durations(edf_factory):
    events = [(0, 2, None, "unknown"), (0, -1, 0.5, "before"), (1, 2.5, 2, "outside")]
    metadata = inspect_edf(edf_factory(events=events))
    assert [a.description for a in metadata.annotations] == ["unknown", "before", "outside"]
    assert metadata.annotations[0].duration_seconds is None
    assert metadata.annotations[1].onset_seconds == -1
    assert metadata.annotations[-1].duration_seconds == 2
    assert {"annotation_order", "annotation_outside_recording", "reader_annotation_normalization"} <= codes(metadata)


def test_fractional_record_start_is_explicit(edf_factory):
    metadata = inspect_edf(edf_factory(start_offset=0.25))
    assert metadata.start_offset_seconds == 0.25
    assert metadata.annotations[0].source_onset_seconds == 0.25
    assert metadata.annotations[0].onset_seconds == 0


@pytest.mark.parametrize(("offset", "value", "message"), [
    (0, b"1       ", "header"),
    (184, b"1       ", "header length"),
    (192, b"EDF+D", "Discontinuous"),
    (236, b"-1      ", "record count"),
    (244, b"nan     ", "numeric"),
    (252, b"9999", "channel"),
])
def test_invalid_or_unsupported_headers(edf_factory, offset, value, message):
    path = edf_factory()
    raw = bytearray(path.read_bytes())
    raw[offset:offset + len(value)] = value
    path.write_bytes(raw)
    with pytest.raises(IngestionError, match=message):
        inspect_edf(path)


@pytest.mark.parametrize("change", ["truncated", "extra", "empty", "wrong_extension"])
def test_invalid_file_shapes(edf_factory, change):
    path = edf_factory()
    if change == "wrong_extension":
        path = path.rename(path.with_suffix(".bdf"))
    else:
        raw = path.read_bytes()
        path.write_bytes({"truncated": raw[:-1], "extra": raw + b"x", "empty": b""}[change])
    with pytest.raises(IngestionError):
        inspect_edf(path)


@pytest.mark.parametrize("limit", [ReadLimits(file_bytes=256), ReadLimits(decoded_bytes=100),
                                     ReadLimits(channels=1), ReadLimits(annotations=2)])
def test_resource_budgets_are_enforced(edf_factory, limit):
    with pytest.raises(IngestionError, match="budget"):
        inspect_edf(edf_factory(), limit)


def test_malformed_and_discontinuous_annotation_records(edf_factory):
    path = edf_factory()
    original = path.read_bytes()
    for old, new in [(b"+1\x14\x14\x00", b"+9\x14\x14\x00"), (b"+0\x151", b"+0\x15x")]:
        path.write_bytes(original.replace(old, new))
        with pytest.raises(IngestionError):
            inspect_edf(path)


def test_limits_reject_invalid_types():
    for value in [True, 0, -1, 1.5]:
        with pytest.raises(ValueError):
            replace(ReadLimits(), file_bytes=value)


def test_negative_gain_with_nonunity_scale_and_offset(edf_factory):
    path = edf_factory(labels=("EEG C3",), physical_ranges=[(200, -100)])
    metadata = inspect_edf(path)
    assert metadata.channels[0].physical_min == 200
    assert metadata.channels[0].physical_max == -100
    with mne.io.read_raw_edf(path, preload=False, verbose="WARNING") as raw:
        # Independent linear calibration: endpoints map -100 -> 200 uV,
        # +100 -> -100 uV; the midpoint maps to +50 uV.
        assert raw.get_data(start=0, stop=3)[0].tolist() == pytest.approx([200e-6, 50e-6, -100e-6])


def test_equal_physical_endpoints_remain_invalid(edf_factory):
    with pytest.raises(IngestionError, match="calibration"):
        inspect_edf(edf_factory(physical_ranges=[(10, 10), (-100, 100)]))


@pytest.mark.parametrize("digital_max", [-100, -101, 32768])
def test_equal_reversed_or_out_of_range_digital_endpoints_are_invalid(edf_factory, digital_max):
    path = edf_factory()
    data = bytearray(path.read_bytes())
    # EDF header columns: labels, transducers, units, physical min/max, digital min.
    offset = 256 + (16 + 80 + 8 + 8 + 8 + 8) * 3
    data[offset:offset + 8] = str(digital_max).encode().ljust(8, b" ")
    path.write_bytes(data)
    with pytest.raises(IngestionError, match="calibration"):
        inspect_edf(path)


@pytest.mark.parametrize("error", [ValueError("reader parsing detail"), EOFError("short input")])
def test_expected_reader_errors_preserve_the_cause(edf_factory, monkeypatch, error):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(mne.io, "read_raw_edf", fail)
    with pytest.raises(IngestionError, match="could not parse") as caught:
        inspect_edf(edf_factory())
    assert caught.value.__cause__ is error


@pytest.mark.parametrize("error", [TypeError("programming defect"), AssertionError("invariant"), RuntimeError("unexpected")])
def test_unexpected_reader_defects_are_not_reclassified(edf_factory, monkeypatch, error):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(mne.io, "read_raw_edf", fail)
    with pytest.raises(type(error)) as caught:
        inspect_edf(edf_factory())
    assert caught.value is error
