import { COURTYARD, PLAYROOM as room } from '../../src/config.js';
import { clubhouseLayout, clubhouseSkirting, clubhouseWallBoxes } from '../../src/clubhousefinish.js';
import { webToUnrealRounded as unreal } from './coordinates.mjs';

/** The hidden room's navigable shell and static cinema fittings in the web's actual world coordinates (#2352). */
export function clubhouseMeasurements() {
  const x = room.w / 2, z = room.d / 2, h = room.ceiling;
  const { seat, screen } = room.furniture.cinema;
  const { x0, x1, z0, ridge } = COURTYARD.playhouse;
  const doorX = (x0 + x1) / 2;
  const point = (a, y, b) => unreal([room.x + a, y, room.z + b]);
  const box = (role, colour, [a, b, low, high, c, d], blocks = true) => ({
    role, colour, min: point(a, low, c), max: point(b, high, d), blocks,
  });
  const layout = clubhouseLayout();
  const wallBoxes = clubhouseWallBoxes(layout);
  const boxes = [
    box('floor', room.colors.floor, [-x, x, -.1, 0, -z, z]),
    box('ceiling', room.colors.ceiling, [-x, x, h, h + .1, -z, z]),
    ...wallBoxes.map(b => box('wall', room.colors.wall, b)),
    ...clubhouseSkirting(wallBoxes).map(b => box('skirting', room.colors.trim, b, false)),
    box('exitDoor', room.colors.door, [-room.door.w / 2, room.door.w / 2, 0, room.door.h, z - .04, z], false),
    box('cinemaRug', 0x6a2631, [screen.x + .12, seat.rowX[1] + seat.depth / 2 + .15, 0, room.finish.rugHeight, -3.75, .48], false),
    box('screenFrame', 0x553b35, [screen.x - .02, screen.x + .06, screen.bottom - .08, screen.bottom + screen.h + .08,
      screen.z - screen.w / 2 - .08, screen.z + screen.w / 2 + .08]),
    box('screen', 0x17171d, [screen.x + .06, screen.x + .075, screen.bottom, screen.bottom + screen.h,
      screen.z - screen.w / 2, screen.z + screen.w / 2], false),
    box('screenValance', 0x8e2635, [screen.x + .025, screen.x + .13, screen.bottom + screen.h + .08, h,
      -z, room.clubhouse.front - room.clubhouse.wall / 2], false),
  ];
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
  const ceilingLights = [-2 * room.clubhouse.side, 0, 2 * room.clubhouse.side].flatMap(a =>
    [(-z + room.clubhouse.front) / 2, (z + room.clubhouse.front) / 2].map(b => ({
      at: point(a, h - room.appearance.lampDrop, b), colour: room.appearance.lampColor,
    })));
  const signs = layout.signs.map(s => ({ text: s.text, at: point(s.x, s.y, s.z), size: Math.round(s.h * 74), facesSouth: true }));
  signs.push({ text: room.exitSigns.text, at: point(0, room.exitSigns.y, z - room.exitSigns.offset),
    size: Math.round(room.exitSigns.h * 74), facesSouth: false });
  return {
    version: 1, boxes, ceilingLights, signs,
    arrived: point(0, 0, z - room.standOff),
    outside: unreal([doorX, 0, z0 - room.outside]),
    entrance: { center: unreal([doorX, ridge / 2, z0 - .12]), extent: unreal([(x1 - x0) / 2, ridge / 2, .15]) },
    exit: { center: point(0, h / 2, z - .2), extent: unreal([(room.door.w + .1) / 2, h / 2, .25]) },
    source: 'src/clubhousefinish.js layout, walls and skirting; src/playroom.js arrival, outsideSpot and static BIO fittings; src/courtyard.js playhouse target',
  };
}
