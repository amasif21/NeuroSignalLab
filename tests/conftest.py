"""Tiny synthetic EDFs, written independently using the public EDF layout.

No external recording, network access, exporter dependency or mocked MNE reader.
Each channel contains a repeating calibration pattern of -100, 0, +100 counts.
"""

import struct

import pytest


@pytest.fixture
def edf_factory(tmp_path):
    def make(name="synthetic.edf", *, labels=("C3", "C4"), rates=None, units=None,
             records=3, plus=True, events=None, start_offset=0.0, physical_ranges=None):
        count = len(labels)
        rates = list(rates or [160] * count)
        units = list(units or ["uV"] * count)
        physical_ranges = physical_ranges or [(-100, 100)] * count
        events = [(i, i + start_offset, 1, f"T{i}") for i in range(records)] if events is None else events

        def field(value, width):
            raw = str(value).encode("ascii")
            assert len(raw) <= width
            return raw.ljust(width, b" ")

        total = count + int(plus)
        fixed = b"".join(field(value, width) for value, width in [
            ("0", 8), ("X X X X", 80), ("Startdate 01-JAN-2024 X X X", 80),
            ("01.01.24", 8), ("00.00.00", 8), (256 * (total + 1), 8),
            ("EDF+C" if plus else "", 44), (records, 8), (1, 8), (total, 4),
        ])
        columns = [
            (16, [*labels, *(["EDF Annotations"] if plus else [])]),
            (80, [""] * total),
            (8, [*units, *([""] if plus else [])]),
            (8, [pair[0] for pair in physical_ranges] + ([-32768] if plus else [])),
            (8, [pair[1] for pair in physical_ranges] + ([32767] if plus else [])),
            (8, [-100] * count + ([-32768] if plus else [])),
            (8, [100] * count + ([32767] if plus else [])),
            (80, [""] * total),
            (8, [*rates, *([128] if plus else [])]),
            (32, [""] * total),
        ]
        result = bytearray(fixed + b"".join(field(value, width) for width, values in columns for value in values))
        for record in range(records):
            for rate in rates:
                result.extend(struct.pack("<" + "h" * rate, *[(-100, 0, 100)[i % 3] for i in range(rate)]))
            if plus:
                tal = f"{record + start_offset:+g}\x14\x14\x00".encode()
                for source_record, onset, duration, text in events:
                    if source_record == record:
                        timing = f"{onset:+g}" + (f"\x15{duration:g}" if duration is not None else "")
                        tal += (timing + "\x14" + text + "\x14\x00").encode("utf-8")
                assert len(tal) <= 256
                result.extend(tal.ljust(256, b"\x00"))
        path = tmp_path / name
        path.write_bytes(result)
        return path
    return make
