from ivs_engine.clock import PtsClock, is_plausible, ntp_ns_to_unix_ms

NTP0 = (2_208_988_800 + 1_800_000_000) * 10**9


def test_ntp_epoch():
    assert ntp_ns_to_unix_ms(2_208_988_800 * 10**9 + 1_500_000_000) == 1500


def test_unknown_before_sender_report():
    c = PtsClock()
    c.record(0, None)
    assert c.lookup(0) is None


def test_lookup_exact_and_unknown():
    c = PtsClock()
    c.record(1_000, NTP0)
    assert c.lookup(1_000) == ntp_ns_to_unix_ms(NTP0)
    assert c.lookup(9_000_000_000) is None


def test_lookup_tolerates_5_ms():
    c = PtsClock()
    c.record(10**9, NTP0)
    assert c.lookup(10**9 + 5_000_000) == ntp_ns_to_unix_ms(NTP0)
    assert c.lookup(10**9 + 5_000_001) is None


def test_reconnect_resets_clock():
    c = PtsClock()
    c.record(50 * 10**9, NTP0)
    c.record(0, NTP0 + 10**9)
    assert c.lookup(50 * 10**9) is None
    assert c.lookup(0) == ntp_ns_to_unix_ms(NTP0 + 10**9)


def test_keeps_only_last_300_frames():
    c = PtsClock()
    for i in range(301):
        c.record(i * 10**8, NTP0 + i * 10**8)
    assert c.lookup(0) is None
    assert c.lookup(10**8) is not None


def test_frame_from_the_future_is_not_plausible():
    # Terjadi setelah tersambung ulang, sampai laporan RTCP berikutnya (maksimal 10 detik).
    assert not is_plausible(t_ms=1_740, now_ms=1_000)
    assert is_plausible(t_ms=1_050, now_ms=1_000)
    assert is_plausible(t_ms=500, now_ms=1_000)
