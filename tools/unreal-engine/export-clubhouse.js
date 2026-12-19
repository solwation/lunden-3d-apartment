import { COMPUTER_MEDIA, COURTYARD, PLAYROOM as room, POPCORN } from '../../src/config.js';
import { BilliardPhysics } from '../../src/billiardphysics.js';
import { exitSignSpots } from '../../src/clubhouseexit.js';
import { clubhouseLayout, clubhouseSkirting, clubhouseWallBoxes } from '../../src/clubhousefinish.js';
import { POSTER_WALLS, posterLayout } from '../../src/posterlayout.js';
import { webRotationYToUnrealYaw, webToUnrealRounded as unreal } from './coordinates.mjs';
import { Color } from 'three';

const hexNum = (value) => (typeof value === 'number' ? value : Number.parseInt(String(value).replace(/^#/, ''), 16));


// #2988: a wall's facing as an Unreal yaw (the direction its poster looks into the room, POSTER_WALLS n).
const wallYaw = (W) => (W.axis === 'x' ? (W.n > 0 ? 90 : -90) : (W.n > 0 ? 0 : 180));

const BALL_COLOURS = [0xf3f0e5, 0xe8b72b, 0x265bb6, 0xb92528, 0x643d83, 0xdf762a, 0x247046, 0x7e292e, 0x17191a];

// #2988: the wall neon signs' tube colour (src/posterdesigns.js neonSignCell `col`), the colour their spill light takes
const NEON_GLOW = { biljard: 0xffb866, spel: 0x59f3ff, spelpa: 0xff7be0 };

/** #2988: src/playroom.js disco(): the ball's `spots` fixed rays (a golden-angle spiral over the lower hemisphere and a little
 *  up, hue (i x 0.137) mod 1) turning round it `spotSpin` times a second; a spot is `base + perMetre x distance` m across. */
function discoSpots(point) {
  const F = room.furniture.ball, N = F.spots, c = new Color();
  const rays = Array.from({ length: N }, (_, i) => {
    const u = (i + 0.5) / N, y = 0.3 - 1.25 * u, r = Math.sqrt(1 - y * y), a = i * 2.39996;
    const d = [r * Math.cos(a), y, r * Math.sin(a)];
    return { dir: [d[0], d[2], d[1]].map(v => Math.round(v * 1e5) / 1e5), colour: c.setHSL((i * 0.137) % 1, 1, 0.5).getHex() };
  });
  return { centre: point(F.x, F.y, F.z), yawDegreesPerSecond: Math.round(F.spotSpin * 3600) / 10, spot: { base: 0.1, perMetre: 0.035 }, rays,
    source: 'src/playroom.js disco() rays and spot size; PLAYROOM.furniture.ball' };
}

/** The hidden clubhouse's navigable shell, rooms, furniture, lighting and signs in Unreal centimetres (#2352, #2675). */
export function clubhouseMeasurements() {
  const x = room.w / 2, z = room.d / 2, h = room.ceiling;
  const { seat, screen } = room.furniture.cinema;
  const { x0, x1, z0, ridge } = COURTYARD.playhouse;
  const doorX = (x0 + x1) / 2;
  const point = (a, y, b) => unreal([room.x + a, y, room.z + b]);
  const box = (role, colour, [a, b, low, high, c, d], blocks = true, opts = {}) => {
    const out = {
      role,
      colour: hexNum(colour),
      min: point(Math.min(a, b), Math.min(low, high), Math.min(c, d)),
      max: point(Math.max(a, b), Math.max(low, high), Math.max(c, d)),
      blocks,
    };
    if (opts.emissive) out.emissive = true;
    if (opts.shape && opts.shape !== 'box') out.shape = opts.shape;
    if (opts.yaw !== undefined && opts.yaw !== 0) out.yaw = Math.round(opts.yaw * 10) / 10;
    return out;
  };
  const cyl = (role, colour, cx, low, high, cz, rx, rz = rx, blocks = false, opts = {}) =>
    box(role, colour, [cx - rx, cx + rx, low, high, cz - rz, cz + rz], blocks, { ...opts, shape: 'cylinder' });
  const sphere = (role, colour, cx, cy, cz, r, blocks = false, opts = {}) =>
    box(role, colour, [cx - r, cx + r, cy - r, cy + r, cz - r, cz + r], blocks, { ...opts, shape: 'sphere' });

  const layout = clubhouseLayout();
  // #2988: textured planes (posters, neon signs): the face's centre, the Unreal yaw it faces, its size (cm), the baked texture
  const panels = [];
  const panel = (kind, texture, wall, r, zone) => {
    const W = POSTER_WALLS[wall], face = W.n > 0 ? (W.axis === 'x' ? r.z1 : r.x1) : (W.axis === 'x' ? r.z0 : r.x0);
    const cx = W.axis === 'x' ? (r.x0 + r.x1) / 2 : face, cz = W.axis === 'x' ? face : (r.z0 + r.z1) / 2;
    const along = W.axis === 'x' ? r.x1 - r.x0 : r.z1 - r.z0;
    return { kind, texture, centre: point(cx, (r.y0 + r.y1) / 2, cz), yaw: wallYaw(W), sizeCm: [Math.round(along * 1000) / 10, Math.round((r.y1 - r.y0) * 1000) / 10], ...(zone ? { zone } : {}) };
  };
  const wallBoxes = clubhouseWallBoxes(layout);
  const C = room.clubhouse;
  const dw = room.door.w / 2, dh = room.door.h;
  const north = -z, southPart = C.front - C.wall / 2, eastBio = -C.side - C.wall / 2;
  const boxes = [
    box('floor', room.colors.floor, [-x, x, -.1, 0, -z, z]),
    box('ceiling', room.colors.ceiling, [-x, x, h, h + .1, -z, z]),
    ...wallBoxes.map(b => box('wall', room.colors.wall, b)),
    ...clubhouseSkirting(wallBoxes).map(b => box('skirting', room.colors.trim, b, false)),
    // South exit door, frame and handle (src/playroom.js)
    box('exitDoor', room.colors.door, [-dw, dw, 0, dh, z - .03, z], false),
    box('exitDoorFrame', room.colors.trim, [-dw - .07, -dw, 0, dh + .07, z - .04, z], false),
    box('exitDoorFrame', room.colors.trim, [dw, dw + .07, 0, dh + .07, z - .04, z], false),
    box('exitDoorFrame', room.colors.trim, [-dw - .07, dw + .07, dh, dh + .07, z - .04, z], false),
    box('exitDoorHandle', 0x2a2a2a, [dw - .2, dw - .12, .72, .78, z - .07, z - .03], false),
    // Welcome sign board and ceiling hangers (src/playroom.js)
    box('signBoard', 0x17263b, [C.welcome.x - C.welcome.w / 2, C.welcome.x + C.welcome.w / 2,
      C.welcome.y - C.welcome.h / 2, C.welcome.y + C.welcome.h / 2, C.welcome.z - C.wall, C.welcome.z - C.label.offset], false),
    ...[-1, 1].map(side => box('signRod', 0x8b9099, [
      C.welcome.x + side * C.welcome.w / 3 - C.label.offset, C.welcome.x + side * C.welcome.w / 3 + C.label.offset,
      C.welcome.y + C.welcome.h / 2, h,
      C.welcome.z - C.wall / 2 - C.label.offset, C.welcome.z - C.wall / 2 + C.label.offset,
    ], false)),
    // Passage sign backboards above BIO, BILJARD, SPEL (hall side)
    ...[-2 * C.side, 0, 2 * C.side].map(cx => box('signBoard', 0x17263b, [
      cx - C.label.w / 2, cx + C.label.w / 2, C.label.y - C.label.h / 2, C.label.y + C.label.h / 2,
      C.front + C.wall / 2, C.front + C.wall / 2 + C.label.offset,
    ], false)),
    // Disco light switch on south wall east of the exit door
    box('discoSwitch', 0xf2f2f2, [
      room.furniture.discoSwitch.x - .05, room.furniture.discoSwitch.x + .05,
      room.furniture.discoSwitch.y - .07, room.furniture.discoSwitch.y + .07,
      z - .016, z,
    ], false),
    // BIO cinema carpet, screen frame, screen, valance and velvet side curtains
    box('cinemaRug', 0x6a2631, [screen.x + .12, seat.rowX[1] + seat.depth / 2 + .15, 0, room.finish.rugHeight, -3.75, .48], false),
    box('screenFrame', 0x553b35, [screen.x - .02, screen.x + .06, screen.bottom - .08, screen.bottom + screen.h + .08,
      screen.z - screen.w / 2 - .08, screen.z + screen.w / 2 + .08]),
    box('screen', 0x17171d, [screen.x + .06, screen.x + .075, screen.bottom, screen.bottom + screen.h,
      screen.z - screen.w / 2, screen.z + screen.w / 2], false),
    box('screenValance', 0x8e2635, [screen.x + .025, screen.x + .13, screen.bottom + screen.h + .08, h,
      north, southPart], false),
    box('cinemaCurtain', 0x8e2635, [screen.x + .035, screen.x + .125, room.furniture.cinema.curtain.bottom,
      screen.bottom + screen.h + .08, north, screen.z - screen.w / 2 + room.furniture.cinema.curtain.overlap], false),
    box('cinemaCurtain', 0x8e2635, [screen.x + .035, screen.x + .125, room.furniture.cinema.curtain.bottom,
      screen.bottom + screen.h + .08, screen.z + screen.w / 2 - room.furniture.cinema.curtain.overlap, southPart], false),
  ];

  // BIO cinema chairs (2 rows x 4)
  for (const row of seat.rowX) {
    for (const center of seat.z) {
      const a = row - seat.depth / 2, b = row + seat.depth / 2;
      const c = center - seat.width / 2, d = center + seat.width / 2;
      boxes.push(
        box('chairBase', 0x302c2c, [a + .09, b - .07, 0, seat.height - .09, c + .09, d - .09]),
        box('chairSeat', 0x842e42, [a + .025, b - .13, seat.height - .11, seat.height, c + .09, d - .09]),
        box('chairBack', 0x702439, [b - .175, b - .035, seat.height - .025, seat.back, c + .065, d - .065]),
        ...[c, d - .12].map(side => box('chairArm', 0x702439, [a + .02, b - .055, seat.height + .015,
          seat.height + .075, side, side + .12])),
      );
    }
  }

  // BIO 7.1 + height cinema speakers & wall sconces (src/playroomcinema.js)
  {
    const A = room.cinemaAudio, T = A.tower, cs = A.center, sub = A.sub, su = A.surround, rear = A.rear, cl = A.ceiling;
    for (const side of [-1, 1]) {
      const zc = side < 0 ? north + T.wallGap + T.w / 2 : southPart - T.wallGap - T.w / 2;
      boxes.push(
        box('cinemaSpeaker', 0x17171d, [A.frontX - T.d / 2, A.frontX + T.d / 2, T.plinth, T.h, zc - T.w / 2, zc + T.w / 2]),
        box('cinemaSpeakerFoot', 0x8b9099, [A.frontX - .06, A.frontX + .06, 0, T.plinth, zc - T.w / 2 + .02, zc + T.w / 2 - .02]),
      );
    }
    boxes.push(
      box('cinemaSpeaker', 0x17171d, [cs.x - cs.d / 2, cs.x + cs.d / 2, cs.y, cs.y + cs.h, screen.z - cs.w / 2, screen.z + cs.w / 2]),
      box('cinemaSpeaker', 0x17171d, [sub.x - sub.d / 2, sub.x + sub.d / 2, 0, sub.h, sub.z - sub.w / 2, sub.z + sub.w / 2]),
      box('cinemaSpeaker', 0x17171d, [su.x - su.w / 2, su.x + su.w / 2, su.y - su.h / 2, su.y + su.h / 2, north, north + su.d], false),
      box('cinemaSpeaker', 0x17171d, [su.x - su.w / 2, su.x + su.w / 2, su.y - su.h / 2, su.y + su.h / 2, southPart - su.d, southPart], false),
    );
    for (const rz of rear.z) {
      boxes.push(box('cinemaSpeaker', 0x17171d, [eastBio - rear.d, eastBio, rear.y - rear.h / 2, rear.y + rear.h / 2, rz - rear.w / 2, rz + rear.w / 2], false));
    }
    for (const cx of cl.x) for (const cz of cl.z) {
      boxes.push(box('cinemaSpeaker', 0x17171d, [cx - cl.w / 2, cx + cl.w / 2, h - cl.h, h, cz - cl.d / 2, cz + cl.d / 2], false));
    }
    const L = room.sconces;
    const addBioSconce = (sx, sign) => {
      const wall = sign > 0 ? north : southPart;
      boxes.push(
        box('sconcePlate', 0x17171d, [sx - L.w / 2 - .02, sx + L.w / 2 + .02, L.y - L.h / 2 - .02, L.y + L.h / 2 + .02, wall, wall + sign * .02], false),
        box('sconceShade', L.lit, [sx - L.w / 2, sx + L.w / 2, L.y - L.h / 2, L.y + L.h / 2, wall + sign * .02, wall + sign * L.d], false, { emissive: true }),
      );
    };
    for (const sx of L.x.north) addBioSconce(sx, 1);
    for (const sx of L.x.south) addBioSconce(sx, -1);
    // BIO cinema poster frames (src/cinemaposters.js, ready for #2677 live posters)
    const CP = room.cinemaPosters;
    for (const spot of CP.spots) {
      const hw = CP.w / 2, hh = CP.h / 2, fr = CP.frame, dp = CP.depth;
      if (spot.wall === 'north') {
        boxes.push(
          box('cinemaPosterFrame', 0xb8874d, [spot.at - hw - fr, spot.at + hw + fr, CP.y - hh - fr, CP.y + hh + fr, north, north + dp], false),
          box('cinemaPosterFace', 0x17171d, [spot.at - hw, spot.at + hw, CP.y - hh, CP.y + hh, north + dp, north + dp + .005], false),
        );
      } else if (spot.wall === 'south') {
        boxes.push(
          box('cinemaPosterFrame', 0xb8874d, [spot.at - hw - fr, spot.at + hw + fr, CP.y - hh - fr, CP.y + hh + fr, southPart - dp, southPart], false),
          box('cinemaPosterFace', 0x17171d, [spot.at - hw, spot.at + hw, CP.y - hh, CP.y + hh, southPart - dp - .005, southPart - dp], false),
        );
      } else if (spot.wall === 'east') {
        boxes.push(
          box('cinemaPosterFrame', 0xb8874d, [eastBio - dp, eastBio, CP.y - hh - fr, CP.y + hh + fr, spot.at - hw - fr, spot.at + hw + fr], false),
          box('cinemaPosterFace', 0x17171d, [eastBio - dp - .005, eastBio - dp, CP.y - hh, CP.y + hh, spot.at - hw, spot.at + hw], false),
        );
      }
    }
  }

  // Entry hall: Popcorn cart & bin (src/popcorn.js, west end of hall)
  {
    const PC = POPCORN.cart, G = POPCORN.glass, K = POPCORN.kettle, B = POPCORN.button, N = POPCORN.bin;
    const YAW = PC.yaw ?? 0, SIN = Math.sin(YAW), COS = Math.cos(YAW);
    const turn = (lx, lz) => [lx * COS + lz * SIN, -lx * SIN + lz * COS];
    const pbox = (role, col, x0, x1, y0, y1, z0, z1, blocks = true, opts = {}) => {
      const [ax, az] = turn(x0, z0), [bx, bz] = turn(x1, z1);
      return box(role, col, [PC.x + ax, PC.x + bx, y0, y1, PC.z + az, PC.z + bz], blocks, opts);
    };
    const w = PC.w / 2, d = PC.d / 2, y0 = PC.top + PC.counter, y1 = y0 + G.h, kx = (G.x0 + G.x1) / 2;
    const ky = y1 - K.drop, roofTop = y1 + G.roof, sy = roofTop + POPCORN.sign.y;
    boxes.push(
      pbox('popcornCart', 0x1d1d1d, -w + .03, w - .03, PC.base - .04, PC.base, -d + .03, d - .03),
      pbox('popcornCart', 0xc8202a, -w, w, PC.base, PC.top, -d, d),
      pbox('popcornCart', 0x9e1820, -w + .05, w - .05, PC.base + .06, PC.top - .07, -d - .008, -d + .01, false),
      pbox('popcornCart', 0xf2c230, -w - .006, w + .006, PC.top - .05, PC.top - .02, -d - .006, d + .006, false),
      pbox('popcornCart', 0xf3ead2, -w - .02, w + .02, PC.top, y0, -d - .02, d + .02),
      ...[-1, 1].flatMap(s => [
        pbox('popcornWheel', 0x1d1d1d, s * (w + .01), s * (w + .055), 0, PC.wheelR * 2, d * .35 - PC.wheelR, d * .35 + PC.wheelR, true),
        pbox('popcornLeg', 0x8b9099, s * (w - .095), s * (w - .065), 0, PC.base, -d + .065, -d + .095, false),
      ]),
      // Glass case gold posts, roof, kettle, heat lamp and sign backing
      ...[G.x0, G.x1].flatMap(gx => [G.z0, G.z1].map(gz =>
        pbox('popcornCase', 0xd4a83a, gx - .012, gx + .012, y0, y1, gz - .012, gz + .012, false))),
      pbox('popcornRoof', 0xc8202a, G.x0 - .03, G.x1 + .03, y1, roofTop, G.z0 - .03, G.z1 + .03, false),
      pbox('popcornRoof', 0xf2c230, G.x0 - .036, G.x1 + .036, y1, y1 + .016, G.z0 - .036, G.z1 + .036, false),
      pbox('popcornLamp', 0xfff6dc, G.x0 + .03, G.x1 - .03, y1 - .014, y1 - .002, G.z0 + .03, G.z1 - .03, false, { emissive: true }),
      pbox('popcornKettle', 0x8b9099, kx - K.r, kx + K.r, ky - K.h, ky, -K.r, K.r, false, { shape: 'cylinder' }),
      pbox('popcornButton', 0xf2c230, B.x - B.r, B.x + B.r, B.y - B.r, B.y + B.r, -d - .03, -d, false),
      pbox('popcornSignBoard', 0x17263b, kx - POPCORN.sign.w / 2 - .012, kx + POPCORN.sign.w / 2 + .012,
        sy - POPCORN.sign.h / 2 - .012, sy + POPCORN.sign.h / 2 + .012, .002, .018, false),
      // Bin beside the popcorn cart in the south-west corner
      cyl('popcornBin', 0x3f5a4a, N.x, 0, N.h, N.z, N.r, N.r, true),
      cyl('popcornBinRim', 0x1a1d1c, N.x, N.h, N.h + .03, N.z, N.r * 1.06, N.r * 1.06, false),
    );
  }

  // BILJARD room: round rug, billiard table + racked balls, wall scoreboard, cue rack + 4 cues, DJ podium/booth, disco ball, corner speakers, pendants, sconces
  {
    const B = room.billiards, L = B.length, W = B.width, H = B.height, A = B.rail, F = B.finish;
    // Table is rotated by yaw = PI/2 around Y: table-local (tx, tz) -> room-local (B.x + tz, B.z - tx)
    const tbox = (role, col, tx0, tx1, y0, y1, tz0, tz1, blocks = false, opts = {}) =>
      box(role, col, [B.x + tz0, B.x + tz1, y0, y1, B.z - tx1, B.z - tx0], blocks, opts);
    const U = B.rug, rh = room.finish.rugHeight;
    boxes.push(
      cyl('billiardRug', U.colour, B.x, 0, rh, B.z, U.radius, U.radius, false),
      cyl('billiardRugRing', U.ringColour, B.x, rh, rh + .002, B.z, U.radius - U.ring[1], U.radius - U.ring[1], false),
      cyl('billiardRugInner', U.colour, B.x, rh + .002, rh + .004, B.z, U.radius - U.ring[0], U.radius - U.ring[0], false),
      // Main blocking table body & felt
      tbox('billiardTable', 0x593c29, -(L / 2 + A), L / 2 + A, H - .18, H - .02, -(W / 2 + A), W / 2 + A, true),
      tbox('billiardFelt', 0x226b55, -L / 2, L / 2, H - .025, H, -W / 2, W / 2, false),
      // 4 tapered legs
      ...[-L / 2 + .16, L / 2 - .16].flatMap(lx => [-W / 2 + .1, W / 2 - .1].map(lz =>
        cyl('billiardLeg', 0x302820, B.x + lz, 0, H - .18, B.z - lx, B.leg / 2, B.leg / 2, false))),
      // Rails & cushions along long and short sides
      ...[-1, 1].flatMap(sz => [
        tbox('billiardRail', F.woodColour, -(L / 2 + A), L / 2 + A, H, H + B.railH,
          sz > 0 ? W / 2 + A * F.cushionShare : -(W / 2 + A), sz > 0 ? W / 2 + A : -(W / 2 + A * F.cushionShare), true),
        tbox('billiardCushion', 0x226b55, -L / 2 + B.pocketR, L / 2 - B.pocketR, H, H + B.railH * .72,
          sz > 0 ? W / 2 : -(W / 2 + A * F.cushionShare), sz > 0 ? W / 2 + A * F.cushionShare : -W / 2, false),
      ]),
      ...[-1, 1].flatMap(sx => [
        tbox('billiardRail', F.woodColour,
          sx > 0 ? L / 2 + A * F.cushionShare : -(L / 2 + A), sx > 0 ? L / 2 + A : -(L / 2 + A * F.cushionShare),
          H, H + B.railH, -(W / 2 + A), W / 2 + A, true),
        tbox('billiardCushion', 0x226b55,
          sx > 0 ? L / 2 : -(L / 2 + A * F.cushionShare), sx > 0 ? L / 2 + A * F.cushionShare : -L / 2,
          H, H + B.railH * .72, -W / 2 + B.pocketR, W / 2 - B.pocketR, false),
      ]),
    );
    const physics = new BilliardPhysics(B);
    for (const [px, pz] of physics.pockets) {
      boxes.push(cyl('billiardPocket', 0x080b09, B.x + pz, H, H + .006, B.z - px, B.pocketR, B.pocketR, false));
    }
    for (const ball of physics.balls) {
      const col = BALL_COLOURS[ball.id < 9 ? ball.id : ball.id - 8];
      boxes.push(sphere('billiardBall', col, B.x + ball.z, H + B.ballR, B.z - ball.x, B.ballR, false));
    }
    // Billiard wall scoreboard on BILJARD west wall (ready for #2679)
    const BD = B.board, bx = -C.side + C.wall / 2 + BD.wallGap;
    boxes.push(
      box('billiardBoardFrame', 0x302820, [bx - BD.depth / 2, bx + BD.depth / 2, BD.y - BD.height / 2 - BD.rim, BD.y + BD.height / 2 + BD.rim,
        B.z - BD.width / 2 - BD.rim, B.z + BD.width / 2 + BD.rim], false),
      box('billiardBoardFace', 0x142b29, [bx + BD.depth / 2, bx + BD.depth / 2 + .006, BD.y - BD.height / 2, BD.y + BD.height / 2,
        B.z - BD.width / 2, B.z + BD.width / 2], false),
    );
    // Wall-mounted cue rack & 4 cues on BILJARD east wall (src/playroomcues.js)
    const CR = B.cueRack, rhw = CR.w / 2;
    boxes.push(
      box('cueRack', 0x553b35, [CR.x - .018, CR.x, CR.y - CR.h / 2, CR.y + CR.h / 2, CR.z - rhw, CR.z + rhw], false),
      box('cueRack', 0x553b35, [CR.x - .065, CR.x, .55, .58, CR.z - rhw, CR.z + rhw], false),
      box('cueRack', 0x553b35, [CR.x - .065, CR.x, 1.45, 1.48, CR.z - rhw, CR.z + rhw], false),
      box('cueRackTrim', 0xb8874d, [CR.x - .07, CR.x - .065, .57, .58, CR.z - rhw - .005, CR.z + rhw + .005], false),
      box('cueRackTrim', 0xb8874d, [CR.x - .07, CR.x - .065, 1.47, 1.48, CR.z - rhw - .005, CR.z + rhw + .005], false),
    );
    for (const k of [-1.5, -.5, .5, 1.5]) {
      const cz = CR.z + k * CR.spacing;
      boxes.push(cyl('billiardCue', 0x976333, CR.x - .045, .58, .58 + B.cueLength, cz, .009, .009, false));
    }

    // DJ booth: step-up podium (20 cm, under PLAYER.stepUp), counter, mixer & turntables, LED strips (src/playroom.js)
    const DJ = room.dj, PD = DJ.podium, DL = DJ.led;
    boxes.push(
      box('djPodium', 0x17171d, [PD.x0, PD.x1, 0, PD.h - .012, PD.z0, PD.z1], true),
      box('djPodiumTop', 0x553b35, [PD.x0, PD.x1, PD.h - .012, PD.h, PD.z0, PD.z1], true),
      box('djCounter', 0x17171d, [DJ.x - DJ.w / 2, DJ.x + DJ.w / 2, PD.h, DJ.h - DJ.top, DJ.z - DJ.d / 2, DJ.z + DJ.d / 2], true),
      box('djCounterTop', 0x553b35, [DJ.x - DJ.w / 2 - .02, DJ.x + DJ.w / 2 + .02, DJ.h - DJ.top, DJ.h, DJ.z - DJ.d / 2 - .02, DJ.z + DJ.d / 2 + .02], true),
      box('djPanel', 0x17171d, [DJ.x - DJ.panel.w / 2, DJ.x + DJ.panel.w / 2, DJ.h, DJ.h + DJ.panel.top, DJ.z - DJ.panel.d / 2, DJ.z + DJ.panel.d / 2], false),
      box('djMixer', 0x8b9099, [DJ.x - .12, DJ.x + .12, DJ.h + DJ.panel.top, DJ.h + DJ.panel.top + .01, DJ.z - .18, DJ.z + .18], false),
      box('djLed', DL.colors[0], [PD.x0, PD.x1, PD.h * .3, PD.h * .3 + DL.h, PD.z1, PD.z1 + DL.t], false, { emissive: true }),
      box('djLed', DL.colors[1], [PD.x0 - DL.t, PD.x0, PD.h * .3, PD.h * .3 + DL.h, PD.z0, PD.z1], false, { emissive: true }),
      box('djLed', DL.colors[1], [DJ.x - DJ.w / 2, DJ.x + DJ.w / 2, PD.h + .1, PD.h + .1 + DL.h, DJ.z + DJ.d / 2, DJ.z + DJ.d / 2 + DL.t], false, { emissive: true }),
    );
    DJ.controls.deckX.forEach((dx, idx) => {
      boxes.push(
        cyl('djPlatter', 0x8b9099, DJ.x + dx, DJ.h + .053, DJ.h + .063, DJ.z, .168, .168, false),
        cyl('djVinyl', 0x16191c, DJ.x + dx, DJ.h + .063, DJ.h + .071, DJ.z, .155, .155, false),
        cyl('djLabel', idx === 0 ? 0xd9534f : 0x337ab7, DJ.x + dx, DJ.h + .071, DJ.h + .075, DJ.z, .052, .052, false),
      );
    });

    // Disco ball above the DJ booth (static mount, cord and silver sphere; animation/switching in #2676)
    const FB = room.furniture.ball;
    boxes.push(
      box('discoMount', 0x8b9099, [FB.x - .04, FB.x + .04, h - .03, h, FB.z - .04, FB.z + .04], false),
      cyl('discoCord', 0x8b9099, FB.x, FB.y + FB.r, h - .03, FB.z, .006, .006, false),
      sphere('discoBall', 0xd8dfe8, FB.x, FB.y, FB.z, FB.r, false),
    );

    // 4 corner ceiling speakers in BILJARD (src/playroom.js)
    const sp = room.speakers, sb = sp.bounds;
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      const lx = sx < 0 ? sb.x0 + sp.inset : sb.x1 - sp.inset;
      const lz = sz < 0 ? sb.z0 + sp.inset : sb.z1 - sp.inset;
      const ly = h - sp.drop;
      const aimYaw = webRotationYToUnrealYaw(Math.atan2((sb.x0 + sb.x1) / 2 - lx, (sb.z0 + sb.z1) / 2 - lz));
      boxes.push(
        box('djSpeakerBracket', 0x8b9099, [lx - .03, lx + .03, ly + sp.h / 2, h, lz - .03, lz + .03], false),
        box('djSpeaker', 0x17171d, [lx - sp.d / 2, lx + sp.d / 2, ly - sp.h / 2, ly + sp.h / 2, lz - sp.w / 2, lz + sp.w / 2], false, { yaw: aimYaw }),
      );
    }

    // 2 green pub pendant lamps over the billiard table (src/playroomposters.js)
    const P = room.posters.pendants;
    for (const pz of P.z) {
      boxes.push(
        cyl('pendantCord', 0x222222, P.x, P.bottom + P.h, h, pz, P.cord, P.cord, false),
        cyl('pendantShade', P.shade, P.x, P.bottom + .02, P.bottom + P.h, pz, P.rBottom, P.rBottom, false),
        cyl('pendantRim', P.rim, P.x, P.bottom, P.bottom + .02, pz, P.rBottom * 1.02, P.rBottom * 1.02, false),
        cyl('pendantGlow', P.glow, P.x, P.bottom + .005, P.bottom + .025, pz, P.rBottom * .82, P.rBottom * .82, false, { emissive: true }),
      );
    }
  }

  // SPEL room: 4 themed gaming stations (pc-lime skips desk/monitor/keyboard owned by build_clubhouse_blocks.py),
  // PC drawer pedestals + dual-chamber RGB towers, racing chairs, pattern rug, shelves, hex LED clusters, neon runs, diamond lines, floor lamps
  {
    const D = COMPUTER_MEDIA.desk, PC = COMPUTER_MEDIA.pc;
    const [pw, ph, pd] = PC.pedestal, [cw, ch, cd] = PC.case;
    const stations = COMPUTER_MEDIA.stations.filter(s => s.clubhouse);
    const stationBox = (s, role, col, [w, ht, dp], [lx, ly, lz], blocks = true, opts = {}) => {
      const cos = Math.cos(s.yaw), sin = Math.sin(s.yaw), ox = s.x - room.x, oz = s.z - room.z;
      const toRoom = (a, b) => [ox + a * cos + b * sin, oz - a * sin + b * cos];
      const [ax, az] = toRoom(lx - w / 2, lz - dp / 2), [bx, bz] = toRoom(lx + w / 2, lz + dp / 2);
      return box(role, col, [ax, bx, ly - ht / 2, ly + ht / 2, az, bz], blocks, opts);
    };
    for (const s of stations) {
      const accent = hexNum(s.color), isLime = s.id === 'pc-lime';
      const H = D.height, M = D.monitorY, wing = D.wing, wa = wing.angle, ww = wing.width, wh = D.monitorHeight - .02;
      const ox = s.x - room.x, oz = s.z - room.z, cos = Math.cos(s.yaw), sin = Math.sin(s.yaw);
      if (!isLime) {
        boxes.push(
          stationBox(s, 'gamingDesk', 0x1b1d24, [D.width, D.top, D.depth], [0, H - D.top / 2, 0], true),
          ...[-1, 1].flatMap(sx => [-1, 1].map(sz =>
            stationBox(s, 'gamingDeskLeg', 0x8b9099, [D.leg, H - D.top, D.leg],
              [sx * (D.width / 2 - D.leg), (H - D.top) / 2, sz * (D.depth / 2 - D.leg)], false))),
          stationBox(s, 'gamingMonitor', 0x15171d, [D.monitorWidth + .024, D.monitorHeight + .024, D.monitorDepth], [0, M, -D.monitorDepth / 2], false),
          stationBox(s, 'gamingScreen', COMPUTER_MEDIA.offColor, [D.monitorWidth, D.monitorHeight, .006], [0, M, .003], false),
          stationBox(s, 'gamingMonitorStand', 0x2a2d36, [.034, M + .1 - H, .034], [0, (M + .1 + H) / 2, -D.depth / 2 + .03], false),
          stationBox(s, 'gamingKeyboard', 0x15171d, [D.keyboard[0] + .03, .016, D.keyboard[2] + .016], [-.08, H + .016, D.depth / 3], false),
          stationBox(s, 'gamingKeyboardRgb', accent, [D.keyboard[0] * .92, .006, D.keyboard[2] * .75], [-.08, H + .027, D.depth / 3], false, { emissive: true }),
        );
      }
      // Desk LED lip, desk mat, mouse & headset stand (safe around pc-lime's existing desk/monitor)
      boxes.push(
        stationBox(s, 'gamingDeskLed', accent, [D.width - .08, .016, .012], [0, H - D.top - .012, D.depth / 2 + .005], false, { emissive: true }),
        stationBox(s, 'gamingMat', 0x0c0d12, [D.mat[0], .006, D.mat[1]], [0, H + .003, D.mat[2]], false),
        stationBox(s, 'gamingMouse', 0x15171d, [.062, .028, .108], [.36, H + .022, D.depth / 3], false),
        stationBox(s, 'gamingHeadset', 0x23252d, [.14, .25, .11], [-.57, H + .13, -.2], false),
      );
      // Angled side wing monitors with glowing accent faces
      for (const side of [-1, 1]) {
        const lcx = side * (D.monitorWidth / 2 + .016 + ww / 2 * Math.cos(wa));
        const lcz = ww / 2 * Math.sin(wa);
        const wx = ox + lcx * cos + lcz * sin, wz = oz - lcx * sin + lcz * cos;
        const wingYaw = webRotationYToUnrealYaw(s.yaw - side * wa);
        const rad = (wingYaw * Math.PI) / 180;
        const gx = wx + Math.cos(rad) * .013, gz = wz + Math.sin(rad) * .013;
        boxes.push(
          box('gamingWing', 0x15171d, [wx - .012, wx + .012, M - wh / 2 - .01, M + wh / 2 + .01, wz - ww / 2, wz + ww / 2], false, { yaw: wingYaw }),
          box('gamingWingGlow', accent, [gx - .003, gx + .003, M - wh / 2 + .01, M + wh / 2 - .01, gz - ww / 2 + .02, gz + ww / 2 - .02], false, { yaw: wingYaw, emissive: true }),
        );
      }
      // Drawer pedestal & dual-chamber RGB gaming PC right of each desk (pcPedestalRect)
      const px = D.width / 2 + PC.gap + pw / 2;
      boxes.push(
        stationBox(s, 'pcPedestal', 0x2a2c33, [pw, ph, pd], [px, ph / 2, PC.z], true),
        stationBox(s, 'pcPedestalLed', accent, [pw - .04, .008, .008], [px, ph - .025, PC.z + pd / 2 + .004], false, { emissive: true }),
        stationBox(s, 'pcCase', 0x15171c, [cw, ch, cd], [px, ph + ch / 2, PC.z], true),
        stationBox(s, 'pcRgb', accent, [cw * .55, ch * .78, .01], [px + .04, ph + ch / 2, PC.z + cd / 2 + .004], false, { emissive: true }),
        stationBox(s, 'pcRgb', accent, [.01, ch * .65, cd * .72], [px + cw / 2 + .004, ph + ch / 2, PC.z], false, { emissive: true }),
      );
      // Racing gaming chair (pc-lime keeps non-blocking so #2353/#2818 close-up & walk tests stay unobstructed)
      const cz = D.seatOffset, sy = D.seat, cW = D.chair[0], cD = D.chair[2], chairBlocks = !isLime;
      boxes.push(
        stationBox(s, 'gamingChairBase', 0xa7acb6, [.38, .06, .38], [0, .06, cz], false),
        stationBox(s, 'gamingChairStem', 0xa7acb6, [.055, sy - .12, .055], [0, .09 + (sy - .12) / 2, cz], false, { shape: 'cylinder' }),
        stationBox(s, 'gamingChairSeat', 0x17181d, [cW, .07, cD], [0, sy - .035, cz], chairBlocks),
        stationBox(s, 'gamingChairAccent', accent, [cW + .07, .085, cD * .88], [0, sy - .015, cz], false),
        stationBox(s, 'gamingChairBack', 0x17181d, [.42, .66, .085], [0, sy + .34, cz + .17], chairBlocks),
        stationBox(s, 'gamingChairBackAccent', accent, [.50, .54, .06], [0, sy + .35, cz + .17], false),
      );
    }

    // Big geometric pattern rug under SPEL (src/clubhouseshelves.js)
    const rg = { x: 6, z: -1.8, hx: 2.5, hz: 3.0 };
    boxes.push(
      box('spelRug', 0x10142a, [rg.x - rg.hx, rg.x + rg.hx, 0, .006, rg.z - rg.hz, rg.z + rg.hz], false),
      box('spelRugBorder', 0x7a1d46, [rg.x - rg.hx + .08, rg.x + rg.hx - .08, .006, .008, rg.z - rg.hz + .08, rg.z + rg.hz - .08], false),
      box('spelRugInner', 0x1b2b5c, [rg.x - rg.hx + .24, rg.x + rg.hx - .24, .008, .010, rg.z - rg.hz + .24, rg.z + rg.hz - .24], false),
      box('spelRugCenter', 0x2a1166, [rg.x - .85, rg.x + .85, .010, .012, rg.z - .85, rg.z + .85], false, { yaw: 45 }),
      box('spelRugCenter', 0x58d9ec, [rg.x - .55, rg.x + .55, .012, .014, rg.z - .55, rg.z + .55], false, { yaw: 45 }),
      box('spelRugCenter', 0xc9356b, [rg.x - .28, rg.x + .28, .014, .016, rg.z - .28, rg.z + .28], false, { yaw: 45 }),
    );

    // Floating shelves, glowing underside strips & framed gap posters on SPEL west and east walls (src/clubhouseshelves.js)
    const shelfY = 1.3, shelfT = .03, shelfD = .15, gapPosterY = .9, [gpw, gph] = [.5, .66];
    const figures = [0x5fb4ff, 0xff8f5a, 0x9be564, 0xc99bff, 0xffd34f, 0xff6f91];
    for (const side of [-1, 1]) {
      const mine = stations.filter(s => (s.yaw > 0 ? -1 : 1) === side);
      const face = (side < 0 ? mine[0].bounds[0] : mine[0].bounds[1]) - room.x;
      const toX = (w) => face + (side < 0 ? w : -w);
      const iv = mine.map(s => {
        const lx = D.width / 2 + PC.gap + pw / 2, cz = (s.z - room.z) - lx * Math.sin(s.yaw);
        return { s, lo: Math.min((s.z - room.z) - D.width / 2, cz - pw / 2), hi: Math.max((s.z - room.z) + D.width / 2, cz + pw / 2) };
      }).sort((p, q) => p.lo - q.lo);
      const spans = [];
      iv.forEach((q, i) => {
        spans.push({ lo: q.lo + .05, hi: q.hi - .05, col: hexNum(q.s.color) });
        if (iv[i + 1]) spans.push({ lo: q.hi + .1, hi: iv[i + 1].lo - .1, col: 0x9ad7ff, gap: [q.hi, iv[i + 1].lo] });
      });
      spans.forEach((sp, si) => {
        boxes.push(
          box('spelShelf', 0x1b1d24, [toX(0), toX(shelfD), shelfY - shelfT, shelfY, sp.lo, sp.hi], false),
          box('spelShelfLed', sp.col, [toX(shelfD - .02), toX(shelfD), shelfY - shelfT - .006, shelfY - shelfT, sp.lo + .02, sp.hi - .02], false, { emissive: true }),
        );
        // Representative collectibles on each shelf
        for (let k = 0; k < 3; k++) {
          const u = sp.lo + (sp.hi - sp.lo) * ((k + .5) / 3);
          boxes.push(box('spelShelfItem', figures[(si * 3 + k + (side > 0 ? 2 : 0)) % figures.length],
            [toX(.04), toX(.12), shelfY, shelfY + .13, u - .04, u + .04], false));
        }
        if (sp.gap) {
          const mid = (sp.gap[0] + sp.gap[1]) / 2;
          boxes.push(
            box('spelGapPosterFrame', 0x15171d, [toX(0), toX(.018), gapPosterY - gph / 2 - .02, gapPosterY + gph / 2 + .02, mid - gpw / 2 - .02, mid + gpw / 2 + .02], false),
            box('spelGapPosterArt', 0xa02a82, [toX(.018), toX(.023), gapPosterY - gph / 2, gapPosterY + gph / 2, mid - gpw / 2, mid + gpw / 2], false),
            box('spelGapPosterSun', 0xff9a4f, [toX(.023), toX(.027), gapPosterY - .04, gapPosterY + .12, mid - .08, mid + .08], false, { emissive: true }),
          );
        }
      });
    }

    // SPEL north-wall hexagon acoustic & LED clusters, south-wall LED lines, corner floor lamps (src/clubhouseleds.js)
    const leds = room.posters.leds, Hx = leds.hex;
    const pitch = Math.sqrt(3) * Hx.r + Hx.gap, rowPitch = 1.5 * Hx.r + Hx.gap * Math.sqrt(3) / 2;
    for (const cluster of leds.clusters) {
      const nrows = cluster.rows.length;
      cluster.rows.forEach((rowStr, j) => {
        [...rowStr].forEach((key, i) => {
          const a = cluster.x + (i - (rowStr.length - 1) / 2) * pitch;
          const cy = cluster.y + ((nrows - 1) / 2 - j) * rowPitch;
          const half = Hx.r * .78;
          boxes.push(box('spelHexPanel', Hx.face, [a - half, a + half, cy - half, cy + half, north, north + Hx.depth], false));
          if (key !== 'x' && Hx.colors[key]) {
            const inner = half * .76;
            boxes.push(box('spelHexLed', Hx.colors[key], [a - inner, a + inner, cy - inner, cy + inner,
              north + Hx.depth, north + Hx.depth + Hx.glowDepth], false, { emissive: true }));
          }
        });
      });
    }
    for (const ch of leds.lines.chains) {
      boxes.push(box('spelLedLine', ch.color, [ch.x0, ch.x1, leds.lines.y - .02, leds.lines.y + .02,
        southPart - leds.lines.off - .01, southPart - leds.lines.off + .01], false, { emissive: true }));
    }
    const LP = leds.lamp;
    for (const l of leds.lamps) {
      boxes.push(
        cyl('spelFloorLampBase', 0x15161e, l.x, 0, LP.baseH + .05, l.z, LP.rBase, LP.rBase, true),
        cyl('spelFloorLamp', l.color, l.x, LP.baseH + .05, LP.baseH + LP.h, l.z, LP.rTube * 1.4, LP.rTube * 1.4, false, { emissive: true }),
      );
    }
  }

  // Shared poster layout across Hall, BILJARD and SPEL: wall posters, SPEL ceiling neon runs, interior neon sign boards, BILJARD sconces (src/posterlayout.js)
  {
    const pl = posterLayout();
    // #2988: each poster is the web's own design (clubhouse-textures/PosterNN.png) on a plane at the slab's outer face
    for (const p of pl.posters) panels.push(panel('poster', `Poster${String(p.design).padStart(2, '0')}`, p.wall, p.rect, POSTER_WALLS[p.wall].zone));
    for (const run of pl.runs) {
      const r = run.rect;
      boxes.push(box('neonRun', run.color, [r.x0, r.x1, r.y0, r.y1, r.z0, r.z1], false, { emissive: true }));
    }
    // #2988: the wall neon signs are the web's cells (neonSignCell: the dark panel, the tube outline and the text with its glow)
    for (const s of pl.signs) panels.push({ ...panel('neon', `NeonSign_${s.name}`, s.wall, s.rect), glow: NEON_GLOW[s.name] });
    for (const s of pl.sconces) {
      const r = s.rect, W = POSTER_WALLS[s.wall];
      const plate = { ...r };
      if (W.axis === 'x') {
        plate.z0 = Math.min(W.plane, W.plane + W.n * .02);
        plate.z1 = Math.max(W.plane, W.plane + W.n * .02);
      } else {
        plate.x0 = Math.min(W.plane, W.plane + W.n * .02);
        plate.x1 = Math.max(W.plane, W.plane + W.n * .02);
      }
      boxes.push(
        box('sconcePlate', 0x2a211b, [plate.x0 - (W.axis === 'x' ? .02 : 0), plate.x1 + (W.axis === 'x' ? .02 : 0),
          plate.y0 - .02, plate.y1 + .02, plate.z0 - (W.axis === 'z' ? .02 : 0), plate.z1 + (W.axis === 'z' ? .02 : 0)], false),
        box('sconceShade', room.posters.sconces.lit, [r.x0, r.x1, r.y0, r.y1, r.z0, r.z1], false, { emissive: true }),
      );
    }
    // Green emergency-exit sign backing plates above all 3 passages and the south exit door (src/clubhouseexit.js)
    const E = room.exitSigns;
    for (const spot of exitSignSpots()) {
      boxes.push(box('exitSignPlate', E.green, [spot.x - E.w / 2, spot.x + E.w / 2, E.y - E.h / 2, E.y + E.h / 2,
        spot.z - .006, spot.z + .006], false, { emissive: true }));
    }
  }

  // Ceiling panel rim frames around all 6 diffusers (src/playroom.js)
  {
    const rim = room.appearance.panelRimWidth;
    for (const cx of [-2 * C.side, 0, 2 * C.side]) {
      for (const cz of [(north + C.front) / 2, (z + C.front) / 2]) {
        for (const side of [-1, 1]) {
          const e = cx + side * .6, f = cz + side * .6;
          boxes.push(
            box('ceilingPanelRim', 0xf2f2f2, [e - rim / 2, e + rim / 2, h - .065, h - .025, cz - .6, cz + .6], false),
            box('ceilingPanelRim', 0xf2f2f2, [cx - .6, cx + .6, h - .065, h - .025, f - rim / 2, f + rim / 2], false),
          );
        }
      }
    }
  }

  // Per-zone ceiling lights plus pub billiard pendant lights and SPEL neon bounce accents (#2952)
  const roomLumens = (cx, cz) => {
    if (cz > C.front) return 1550; // entry hall
    if (cx < -C.side) return 1350; // BIO
    if (cx > C.side) return 480;   // SPEL (dim gaming room)
    return 700;                     // BILJARD (warm pub)
  };
  const ceilingLights = [-2 * C.side, 0, 2 * C.side].flatMap(a =>
    [(north + C.front) / 2, (z + C.front) / 2].map(b => ({
      at: point(a, h - room.appearance.lampDrop, b),
      colour: room.appearance.lampColor,
      lumens: roomLumens(a, b),
      radius: 500,
      diffuser: true,
    })));
  for (const pz of room.posters.pendants.z) {
    ceilingLights.push({
      at: point(room.posters.pendants.x, room.posters.pendants.bottom - .04, pz),
      colour: room.posters.pendants.glow,
      lumens: 750,
      radius: 360,
      diffuser: false,
    });
  }
  ceilingLights.push(
    { at: point(4.5, 1.85, -4.3), colour: 0x59f3ff, lumens: 260, radius: 420, diffuser: false },
    { at: point(7.5, 1.85, -4.3), colour: 0xff59cc, lumens: 260, radius: 420, diffuser: false },
  );

  // Signs: hall neon signs, popcorn sign, interior room neon signs, and all 4 NÖDUTGÅNG signs
  const neonColors = C.neon.colors.map(hexNum);
  // #2988: the hall's neon signs are the web's atlas rows (clubhouse-textures/HallSignN.png, src/clubhouse.js clubhouseSigns), facing south
  const signs = [];
  layout.signs.forEach((s, i) => panels.push({
    kind: 'neon', texture: `HallSign${i}`, centre: point(s.x, s.y, s.z + (i === 0 ? 0 : .008)), yaw: 90,
    sizeCm: [Math.round(s.w * 1000) / 10, Math.round(s.h * 1000) / 10], glow: neonColors[i % neonColors.length],
  }));
  // Popcorn sign facing east into the entry hall
  {
    const PC = POPCORN.cart, G = POPCORN.glass, kx = (G.x0 + G.x1) / 2;
    const sy = PC.top + PC.counter + G.h + G.roof + POPCORN.sign.y;
    signs.push({
      text: 'POPCORN',
      at: point(PC.x + .012, sy, PC.z + kx),
      size: Math.round(POPCORN.sign.h * 74),
      facesSouth: false,
      yaw: 0,
      colour: neonColors[4 % neonColors.length],
    });
  }
  // 4 green emergency-exit signs: 3 above room passages + 1 above south exit door
  {
    const E = room.exitSigns;
    for (const spot of exitSignSpots()) {
      signs.push({
        text: E.text,
        at: point(spot.x, E.y, spot.z - .012),
        size: Math.round(E.h * 34),
        facesSouth: false,
        colour: 0xffffff,
      });
    }
  }

  return {
    version: 1, boxes, ceilingLights, signs, panels, disco: discoSpots(point),
    arrived: point(0, 0, z - room.standOff),
    outside: unreal([doorX, 0, z0 - room.outside]),
    entrance: { center: unreal([doorX, ridge / 2, z0 - .12]), extent: unreal([(x1 - x0) / 2, ridge / 2, .15]) },
    exit: { center: point(0, h / 2, z - .2), extent: unreal([(room.door.w + .1) / 2, h / 2, .25]) },
    source: 'src/clubhousefinish.js layout/walls/skirting; src/playroom.js, src/billiards.js, src/playroomcues.js, src/popcorn.js, src/playroomcinema.js, src/computerfurniture.js, src/clubhouseshelves.js, src/posterlayout.js, src/clubhouseexit.js, src/clubhouseleds.js; src/courtyard.js playhouse target',
  };
}
