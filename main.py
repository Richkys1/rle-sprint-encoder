import os

_DIG = [b"0", b"1", b"2", b"3", b"4", b"5", b"6", b"7", b"8", b"9"]
_TAB = [None] * 97 + [
    [bytes([c]) + _DIG[k] for k in range(10)] for c in range(97, 123)
]
# Byte-translate tables for the SWAR path below.
_SAME = bytes([1] + [0] * 255)  # diff byte 0 (same letter) -> 1, else 0
_START = bytes([0] + [255] * 255)  # diff byte nonzero (run start) -> 0xFF
_TENS = bytes(0 if v < 10 else 48 + v // 10 for v in range(256))
_ONES = bytes(0 if v == 0 else 48 + v % 10 for v in range(256))


def _encode_loop(data):
    out = bytearray()
    prev = -1
    cnt = 0
    tab = _TAB
    for c in data:
        if c == prev:
            cnt += 1
        else:
            if cnt:
                out += tab[prev][cnt] if cnt < 10 else bytes([prev]) + str(cnt).encode()
            prev = c
            cnt = 1
    if cnt:
        out += tab[prev][cnt] if cnt < 10 else bytes([prev]) + str(cnt).encode()
    return bytes(out)


def _encode_split(data, diff):
    # Separator byte before every run start, delete the filler, split into
    # runs in C, then join prebuilt letter+count pieces.
    n = len(data)
    buf = bytearray(2 * n)
    buf[::2] = diff.translate(_SAME)
    buf[1::2] = data
    runs = bytes(buf).translate(None, delete=b"\x01").split(b"\x00")[1:]
    tab = _TAB
    return b"".join(
        [tab[r[0]][len(r)] if len(r) < 10 else r[:1] + str(len(r)).encode() for r in runs]
    )


def encode(data):
    n = len(data)
    if n < 20000:
        return _encode_loop(data)
    x = int.from_bytes(data, "big")
    # diff[0] = data[0]; diff[i] = data[i-1] ^ data[i], so a zero byte marks
    # "same letter as previous" and a nonzero byte marks a run start.
    diff = (x ^ (x >> 8)).to_bytes(n, "big")
    if b"\x00" * 14 in diff:
        # Some run is longer than the SWAR cap. Few runs -> split/join wins;
        # many runs -> the plain loop is steadier. Estimate from a sample.
        sample = diff[:16384]
        runs_est = (len(sample) - sample.count(0)) * n // len(sample)
        if runs_est < 160000:
            return _encode_split(data, diff)
        return _encode_loop(data)
    # a[i] = 1 when data[i] == data[i+1]. Treated as one big integer, the
    # shifted ANDs give, byte-parallel, how far each run continues; summing
    # them yields the remaining run length at every position (<= 14 here,
    # so no byte ever carries into its neighbour).
    a = int.from_bytes((diff[1:] + b"\x01").translate(_SAME), "big")
    if not a:
        buf = bytearray(2 * n)
        buf[::2] = data
        buf[1::2] = b"1" * n
        return bytes(buf)
    length = int.from_bytes(b"\x01" * n, "big")
    term = a
    shifted = a
    two_digits = False
    for k in range(1, 14):
        if k > 1:
            shifted <<= 8
            term &= shifted
        if not term:
            break
        if k == 9:
            two_digits = True  # some run reaches length 10
        length += term
    start = int.from_bytes(diff.translate(_START), "big")
    lengths = (length & start).to_bytes(n, "big")  # run length at starts, else 0
    chars = (x & start).to_bytes(n, "big")  # run letter at starts, else 0
    if two_digits:
        buf = bytearray(3 * n)
        buf[::3] = chars
        buf[1::3] = lengths.translate(_TENS)
        buf[2::3] = lengths.translate(_ONES)
    else:
        buf = bytearray(2 * n)
        buf[::2] = chars
        buf[1::2] = lengths.translate(_ONES)
    return bytes(buf).translate(None, delete=b"\x00")


def main():
    name = None
    for entry in os.scandir("/input"):
        if entry.name.endswith(".in"):
            name = entry.name
            break
    with open("/input/" + name, "rb") as f:
        data = f.read().rstrip(b"\r\n")
    os.makedirs("/output", exist_ok=True)
    with open("/output/" + name[:-3] + ".out", "wb") as f:
        f.write(encode(data) + b"\n")


if __name__ == "__main__":
    main()
