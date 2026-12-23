"""AirSkyBoat inner map records, little endian. No transport framing."""
import math
import struct


def decode(data):
    offset = 0
    while offset < len(data):
        if len(data) - offset < 4:
            raise ValueError("partial header")
        header, seq = struct.unpack_from("<HH", data, offset)
        kind, length = header & 511, (header >> 9) * 4
        if length < 4 or offset + length > len(data):
            raise ValueError("invalid record length")
        record = data[offset:offset+length]
        offset += length
        if kind == 0x5b:
            if length != 28:
                raise ValueError("unexpected position size")
            x, y, z, entity, target, rot = struct.unpack_from("<fffIHxB", record, 4)
            if not all(math.isfinite(v) for v in (x,y,z)):
                raise ValueError("invalid coordinates")
            yield seq, entity, "pose", (100*x, 100*z, -100*y, rot*360/256)
        elif kind == 0xdf:
            if length not in (36,40):
                raise ValueError("unexpected health size")
            entity, hp, mp, tp, target, hpp, mpp = struct.unpack_from("<IIIIHBB", record, 4)
            if max(hpp, mpp) > 100:
                raise ValueError("invalid percentage")
            yield seq, entity, "stats", (hp, mp, tp, hpp, mpp)


def demo():
    for i in range(241):
        phase = math.tau*i/240
        for entity, side in ((41,1),(42,-1)):
            t = phase + (0 if side == 1 else math.pi)
            x, z = 12*math.sin(t), 1.35*math.cos(t)
            yaw = round(math.atan2(-1.35*math.sin(t), 12*math.cos(t))*256/math.tau)%256
            yield struct.pack("<HHfffIHxB4x",0x0e5b,i,x,-1.2,z,entity,entity,yaw)
            hp = round(75+25*math.cos(t))
            yield struct.pack("<HHIIIIHBB16x",0x14df,i,entity,hp*10,80,i*10,entity,hp,80)


def timeline(data):
    # One complete state per sample for this offline format only.
    states = {}
    for seq, entity, field, value in decode(data):
        states.setdefault(seq, {}).setdefault(entity, {})[field] = value
    frames = []
    for seq in sorted(states):
        for entity, state in states[seq].items():
            if "pose" in state and "stats" in state:
                frames.append((seq,entity,*state["pose"],*state["stats"]))
    return frames
