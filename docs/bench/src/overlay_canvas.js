/**
 * Pure Canvas 2D renderer for model visual input + Ground Truth vs Prediction coordinate overlays.
 */

function normBoxToPx(box, w, h) {
  if (!box) return null;
  if (Array.isArray(box) && box.length === 4) {
    return [box[0] * w, box[1] * h, box[2] * w, box[3] * h];
  }
  if (typeof box === 'object' && 'x1' in box) {
    return [box.x1 * w, box.y1 * h, box.x2 * w, box.y2 * h];
  }
  return null;
}

function normPtToPx(pt, w, h) {
  if (!pt) return null;
  if (Array.isArray(pt) && pt.length === 2) return [pt[0] * w, pt[1] * h];
  if (typeof pt === 'object' && 'x' in pt && 'y' in pt) return [pt.x * w, pt.y * h];
  return null;
}

function drawLabelPill(ctx, text, x, y, bg, fg = '#ffffff') {
  ctx.save();
  ctx.font = '600 11px ui-monospace, SFMono-Regular, Menlo, monospace';
  const padX = 6;
  const metrics = ctx.measureText(text);
  const bw = metrics.width + padX * 2;
  const bh = 18;
  const bx = Math.max(4, Math.min(ctx.canvas.width - bw - 4, x));
  const by = Math.max(4, y < bh + 4 ? y + 4 : y - bh - 3);
  ctx.fillStyle = bg;
  ctx.beginPath();
  ctx.roundRect(bx, by, bw, bh, 4);
  ctx.fill();
  ctx.fillStyle = fg;
  ctx.fillText(text, bx + padX, by + 13);
  ctx.restore();
}

function drawCrosshair(ctx, x, y, color, label) {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.arc(x, y, 8, 0, Math.PI * 2);
  ctx.moveTo(x - 13, y);
  ctx.lineTo(x + 13, y);
  ctx.moveTo(x, y - 13);
  ctx.lineTo(x, y + 13);
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, 3, 0, Math.PI * 2);
  ctx.fill();
  if (label) drawLabelPill(ctx, label, x + 10, y - 6, color, '#0b0d11');
  ctx.restore();
}

export async function renderOverlayCanvas(canvas, imageUrl, sample, opts = {}) {
  const { showGt = true, showPred = true, imageSlot = 0, stepOverlay = null, isStale = null } = opts;
  let loadedImg = null;
  if (imageUrl) {
    try {
      loadedImg = await new Promise((resolve, reject) => {
        const el = new Image();
        el.onload = () => resolve(el);
        el.onerror = reject;
        el.src = imageUrl;
      });
    } catch {
      loadedImg = null;
    }
  }
  if (isStale && isStale()) return;

  const ctx = canvas.getContext('2d');
  const w = 640;
  const h = 400;
  canvas.width = w;
  canvas.height = h;

  ctx.fillStyle = '#0d0f13';
  ctx.fillRect(0, 0, w, h);

  if (loadedImg) {
    ctx.drawImage(loadedImg, 0, 0, w, h);
  } else if (imageUrl) {
    ctx.fillStyle = '#9aa3b2';
    ctx.font = '13px sans-serif';
    ctx.fillText('Image failed to load: ' + imageUrl, 16, 32);
  }

  if (stepOverlay) {
    const color = stepOverlay.is_repeated_action ? '#ef4444' : '#3b82f6';
    drawLabelPill(
      ctx,
      `Step ${stepOverlay.step} · Action: ${stepOverlay.action} (Opt: ${stepOverlay.optimal_action})`,
      10,
      26,
      color,
      '#ffffff',
    );
    if (stepOverlay.is_repeated_action) {
      drawLabelPill(ctx, `LOOP: ${stepOverlay.loop_reason || 'repeated'}`, 10, 50, '#dc2626', '#ffffff');
    }
    return;
  }

  if (!sample) return;
  const gt = sample.ground_truth || {};
  const pred = sample.prediction || {};

  // Ground Truth Bounding Boxes
  if (showGt) {
    let gtBox = null;
    if (sample.task_type === 'multiview_consistency') {
      gtBox = imageSlot === 0 ? gt.view_a_bbox_norm : gt.view_b_bbox_norm;
    } else if (sample.task_type === 'spatial_relation') {
      const subj = normBoxToPx(gt.subject_bbox_norm, w, h);
      const ref = normBoxToPx(gt.reference_bbox_norm, w, h);
      if (subj) {
        ctx.strokeStyle = '#10b981';
        ctx.lineWidth = 2.5;
        ctx.strokeRect(subj[0], subj[1], subj[2] - subj[0], subj[3] - subj[1]);
        drawLabelPill(ctx, 'A (Subject)', subj[0], subj[1], '#10b981', '#052e16');
      }
      if (ref) {
        ctx.strokeStyle = '#60a5fa';
        ctx.lineWidth = 2.5;
        ctx.strokeRect(ref[0], ref[1], ref[2] - ref[0], ref[3] - ref[1]);
        drawLabelPill(ctx, 'B (Reference)', ref[0], ref[1], '#60a5fa', '#0b0d11');
      }
    } else {
      gtBox = gt.bbox_norm;
    }

    const pxBox = normBoxToPx(gtBox, w, h);
    if (pxBox) {
      ctx.save();
      ctx.strokeStyle = '#10b981';
      ctx.lineWidth = 2.6;
      ctx.fillStyle = 'rgba(16, 185, 129, 0.12)';
      ctx.fillRect(pxBox[0], pxBox[1], pxBox[2] - pxBox[0], pxBox[3] - pxBox[1]);
      ctx.strokeRect(pxBox[0], pxBox[1], pxBox[2] - pxBox[0], pxBox[3] - pxBox[1]);
      drawLabelPill(ctx, 'GT', pxBox[0], pxBox[1], '#10b981', '#052e16');
      ctx.restore();
    }

    const gtCenter = normPtToPx(
      sample.task_type === 'multiview_consistency' && imageSlot === 1 ? gt.view_b_center_norm : gt.center_norm,
      w,
      h,
    );
    if (gtCenter && (sample.task_type === 'click_grounding' || gt.sub_task === 'click_grounding' || (sample.task_type === 'multiview_consistency' && imageSlot === 1))) {
      drawCrosshair(ctx, gtCenter[0], gtCenter[1], '#10b981', 'GT');
    }
  }

  // Predicted Bounding Box / Click Point
  if (showPred && !(sample.task_type === 'multiview_consistency' && imageSlot === 0)) {
    const predBox = normBoxToPx(pred.bbox, w, h);
    if (predBox) {
      ctx.save();
      ctx.strokeStyle = '#f59e0b';
      ctx.lineWidth = 2.4;
      ctx.setLineDash([6, 4]);
      ctx.strokeRect(predBox[0], predBox[1], predBox[2] - predBox[0], predBox[3] - predBox[1]);
      ctx.setLineDash([]);
      const lbl = sample.iou != null ? `Pred (IoU ${sample.iou.toFixed(2)})` : 'Pred';
      drawLabelPill(ctx, lbl, predBox[0], predBox[3] + 20, '#f59e0b', '#111827');
      ctx.restore();
    }

    const predPt = normPtToPx(pred, w, h);
    if (predPt) {
      const hitColor = sample.click_hit ? '#38bdf8' : '#ef4444';
      const gtCenter = normPtToPx(
        sample.task_type === 'multiview_consistency' ? gt.view_b_center_norm : gt.center_norm,
        w,
        h,
      );
      if (showGt && gtCenter) {
        ctx.save();
        ctx.strokeStyle = hitColor;
        ctx.lineWidth = 1.6;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(gtCenter[0], gtCenter[1]);
        ctx.lineTo(predPt[0], predPt[1]);
        ctx.stroke();
        ctx.restore();
      }
      drawCrosshair(ctx, predPt[0], predPt[1], hitColor, sample.click_hit ? 'Pred HIT' : 'Pred MISS');
    }
  }
}
