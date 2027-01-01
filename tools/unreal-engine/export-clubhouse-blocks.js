import { BLOCKS, COMPUTER_MEDIA, PLAYROOM } from '../../src/config.js';
import { BOX, COLORS, KICKS, SHAPES } from '../../src/blocks.js';
import { webRotationYToUnrealYaw, webToUnrealRounded as unreal } from './coordinates.mjs';

function orientations(type, shape) {
  const width = BOX[type] ?? 3;
  const turns = [shape];
  for (let i = 1; i < 4; i++) {
    turns.push(type === 'O' ? shape : turns[i - 1].map(([x, y]) => [width - 1 - y, x]));
  }
  return turns;
}

export function clubhouseBlocksMeasurements() {
  const station = COMPUTER_MEDIA.stations.find(({ id }) => id === 'pc-lime');
  const d = COMPUTER_MEDIA.desk;
  const sin = Math.sin(station.yaw), cos = Math.cos(station.yaw);
  const point = (x, y, z) => unreal([station.x + x * cos + z * sin, y, station.z - x * sin + z * cos]);
  const piece = (role, colour, [w, h, depth], [x, y, z]) => {
    const corners = [-1, 1].flatMap(a => [-1, 1].map(b => point(x + a * w / 2, y, z + b * depth / 2)));
    const [x0, y0] = [Math.min(...corners.map(v => v[0])), Math.min(...corners.map(v => v[1]))];
    const [x1, y1] = [Math.max(...corners.map(v => v[0])), Math.max(...corners.map(v => v[1]))];
    return { role, colour, min: [x0, y0, Math.round((y - h / 2) * 1000) / 10],
      max: [x1, y1, Math.round((y + h / 2) * 1000) / 10], blocks: true };
  };
  const boxes = [
    piece('limeDesk', 0x1b1d24, [d.width, d.top, d.depth], [0, d.height - d.top / 2, 0]),
    ...[-1, 1].flatMap(a => [-1, 1].map(b => piece('limeDeskLeg', 0x8b9099,
      [d.leg, d.height - d.top, d.leg], [a * (d.width / 2 - d.leg), (d.height - d.top) / 2, b * (d.depth / 2 - d.leg)]))),
    piece('limeMonitor', 0x15171d, [d.monitorWidth + .024, d.monitorHeight + .024, d.monitorDepth], [0, d.monitorY, -d.monitorDepth / 2]),
    piece('limeMonitorStand', 0x15171d, [.034, d.monitorY + .1 - d.height, .034], [0, (d.monitorY + .1 + d.height) / 2, -d.depth / 2 + .03]),
    { ...piece('limeKeyboard', 0x23252d, d.keyboard, [-.08, d.height + .025, d.depth / 3]), hidden: true }, // (#3096: spel-furniture.mjs)
  ];
  // #2693: every clubhouse computer's screen (Lime's own above; the others' desks, off-glass and monitors come from
  // export-clubhouse.js, so their screens stand a little in front of that `gamingScreen` box)
  const stations = COMPUTER_MEDIA.stations.filter((s) => s.clubhouse).map((s) => {
    const sn = Math.sin(s.yaw), cs = Math.cos(s.yaw);
    const at = (x, y, z) => unreal([s.x + x * cs + z * sn, y, s.z - x * sn + z * cs]);
    const front = s.id === station.id ? d.bezel / 4 : .01;
    return { station: s.id, label: s.name, accent: Number.parseInt(s.color.slice(1), 16),
      screen: { centre: at(0, d.monitorY, front), yaw: webRotationYToUnrealYaw(s.yaw),
        sizeCm: [d.monitorWidth * 100, d.monitorHeight * 100], approach: at(0, 0, 1.2) } };
  });
  return {
    version: 1, station: station.id, stations, label: station.name, title: 'Klossar', board: 'klossar', boxes,
    screen: { centre: point(0, d.monitorY, d.bezel / 4), yaw: webRotationYToUnrealYaw(station.yaw),
      sizeCm: [d.monitorWidth * 100, d.monitorHeight * 100], approach: point(0, 0, 1.2) },
    canvas: [PLAYROOM.devices.canvas[0], Math.round(PLAYROOM.devices.canvas[0] * d.monitorHeight / d.monitorWidth)],
    rules: { ...BLOCKS, kicks: KICKS, pieces: Object.entries(SHAPES).map(([id, shape]) => ({
      id, colour: Number.parseInt(COLORS[id].slice(1), 16), box: BOX[id] ?? 3, turns: orientations(id, shape),
    })) },
    source: 'src/blocks.js Klossar rules; src/computerfurniture.js and src/playroomdevices.js at COMPUTER_MEDIA pc-lime',
  };
}
