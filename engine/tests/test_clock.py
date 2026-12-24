from ivs_engine.clock import FrameTime, PtsClock, ntp_ns_to_unix_ms, rtp_timestamp

NTP0 = (2_208_988_800 + 1_800_000_000) * 10**9
UNIX0 = 1_800_000_000_000


def test_ntp_epoch():
    assert ntp_ns_to_unix_ms(2_208_988_800 * 10**9 + 1_500_000_000) == 1500


def test_rtp_timestamp_from_packet_header():
    assert rtp_timestamp(bytes.fromhex("8060000100000fa0deadbeef")) == 4000


def test_unknown_before_sender_report():
    c = PtsClock()
    c.record(0, None, 7)
    assert c.lookup(0) is None


def test_later_packet_of_same_frame_can_bring_the_time():
    c = PtsClock()
    c.record(0, None, 7)
    c.record(0, NTP0, 7)
    assert c.lookup(0) == FrameTime(UNIX0, 7)


def test_lookup_exact_and_unknown():
    c = PtsClock()
    c.record(1_000, NTP0, 7)
    assert c.lookup(1_000) == FrameTime(UNIX0, 7)
    assert c.lookup(9_000_000_000) is None


def test_lookup_tolerates_5_ms():
    c = PtsClock()
    c.record(10**9, NTP0, 7)
    assert c.lookup(10**9 + 5_000_000) == FrameTime(UNIX0, 7)
    assert c.lookup(10**9 + 5_000_001) is None


def test_reconnect_resets_clock():
    c = PtsClock()
    c.record(50 * 10**9, NTP0, 7)
    c.record(0, NTP0 + 10**9, 8)
    assert c.lookup(50 * 10**9) is None
    assert c.lookup(0) == FrameTime(UNIX0 + 1000, 8)


def test_keeps_last_300_frames_however_many_packets_each_has():
    c = PtsClock()
    for i in range(301):
        for _ in range(5):
            c.record(i * 10**8, NTP0 + i * 10**8, i)
    assert c.lookup(0) is None
    assert c.lookup(10**8) == FrameTime(UNIX0 + 100, 1)


def test_time_is_never_in_the_future():
    # Setelah tersambung ulang, waktu RTCP bisa meleset sampai laporan berikutnya.
    assert FrameTime(1_740, 7).not_after(1_000) == FrameTime(1_000, 7)
    assert FrameTime(500, 7).not_after(1_000) == FrameTime(500, 7)
