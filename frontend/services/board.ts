/**
 * The drawing, kept outside React state so pointer events never re-render the
 * page. Each new segment is painted on top of what is already there.
 */
export const BOARD_WIDTH = 800;
export const BOARD_HEIGHT = 500;

export type Point = [number, number];

export interface Stroke {
  id: string;
  color: string;
  size: number;
  points: Point[];
}

export class Board {
  private strokes: Stroke[] = [];
  private context: CanvasRenderingContext2D | null = null;

  /** Called by the canvas element when it mounts (and with null on unmount). */
  attach = (canvas: HTMLCanvasElement | null) => {
    this.context = canvas?.getContext('2d') ?? null;
    this.redraw();
  };

  /** Append points to the stroke with this id, creating it if needed. */
  add(segment: Stroke) {
    const last = this.strokes[this.strokes.length - 1];
    if (last?.id === segment.id) {
      const from = last.points[last.points.length - 1];
      last.points.push(...segment.points);
      this.paint(segment, [from, ...segment.points]);
    } else {
      this.strokes.push({ ...segment, points: [...segment.points] });
      this.paint(segment, segment.points);
    }
  }

  remove(id: string) {
    this.strokes = this.strokes.filter((stroke) => stroke.id !== id);
    this.redraw();
  }

  replace(strokes: Stroke[]) {
    this.strokes = strokes.map((stroke) => ({ ...stroke, points: [...stroke.points] }));
    this.redraw();
  }

  private redraw() {
    const context = this.context;
    if (!context) return;
    context.fillStyle = '#ffffff';
    context.fillRect(0, 0, BOARD_WIDTH, BOARD_HEIGHT);
    this.strokes.forEach((stroke) => this.paint(stroke, stroke.points));
  }

  private paint({ color, size }: Stroke, points: Point[]) {
    const context = this.context;
    if (!context || points.length === 0) return;
    context.strokeStyle = color;
    context.lineWidth = size;
    context.lineCap = 'round';
    context.lineJoin = 'round';
    context.beginPath();
    context.moveTo(...points[0]);
    // A single point still has to show up as a dot.
    for (const point of points.length === 1 ? points : points.slice(1)) context.lineTo(...point);
    context.stroke();
  }
}
