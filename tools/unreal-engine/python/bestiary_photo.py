"""Encode a camera readback for Unreal's built-in ImageWrapper and profile SaveGame."""
import struct


def bitmap_header(width, height):
    offset = 54
    size = 4 * width * height
    # Top-down, 8-bit BGRX. The zero fourth channel is padding and the stock decoder makes it opaque.
    return (struct.pack("<2sIII", b"BM", offset + size, 0, offset)
            + struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, size, 0, 0, 0, 0))


PIXELS_PER_FRAME = 2048
ARRAY = "KismetArrayLibrary:"


def begin(g, samples, width, height):
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=samples), B=width * height))
    g.set("PhotoSamples", samples)
    g.set("PhotoOffset", 0)
    header = bitmap_header(width, height)
    image = g.get("PhotoBytes")
    g.run(ARRAY + "Array_Resize", TargetArray=image, Size=len(header) + 4 * width * height)
    for index, value in enumerate(header):
        if value:
            g.run(ARRAY + "Array_Set", TargetArray=image, Index=index, Item=value, bSizeToFit=False)


def encode_batch(g, width, height):
    import player_parts as pp

    size = width * height
    header = bitmap_header(width, height)
    first = g.get("PhotoOffset")
    end = g.op("Min", A=g.op("Add_IntInt", A=first, B=PIXELS_PER_FRAME), B=size)
    index, done = g.count(first, g.op("Subtract_IntInt", A=end, B=1))
    channels = g.node_of("KismetMathLibrary:BreakColor", InColor=g.item(g.get("PhotoSamples"), index))
    image = g.get("PhotoBytes")
    start = g.op("Add_IntInt", A=len(header), B=g.op("Multiply_IntInt", A=index, B=4))
    for offset, channel in enumerate(("B", "G", "R")):
        at = g.op("Add_IntInt", A=start, B=offset)
        value = g.op("Conv_IntToByte", InInt=g.op("FTrunc", A=pp.out(channels, channel)))
        g.run(ARRAY + "Array_Set", TargetArray=image, Index=at, Item=value, bSizeToFit=False)
    next_batch = g.fork(done, 550)
    next_batch.set("PhotoOffset", end)
    next_batch.branch(next_batch.op("EqualEqual_IntInt", A=next_batch.get("PhotoOffset"), B=size))
    return next_batch
