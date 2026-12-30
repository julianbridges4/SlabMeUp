"""
Card Detection Service
Finds a trading card in a photo with OpenCV and returns a deskewed portrait crop.
"""

import base64
import io
import logging
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class CardDetectionService:
    """
    Looks for card-shaped quadrilaterals in several binary views of the photo
    (Canny edges, Otsu threshold and its inverse) and keeps the largest one that:
    - has card proportions,
    - covers a plausible share of the photo (not a speck, not the photo frame itself),
    - is fully inside the photo (a cut-off card can't be graded).
    """

    WORK_SIZE = 800  # longest side used for the search; the crop uses full resolution

    def __init__(self):
        self.min_area_ratio = 0.08  # card must cover at least 8% of the photo
        self.max_area_ratio = 0.92  # anything bigger is the photo frame
        # short side / long side. Cards are 0.714; the margin allows for perspective.
        # Kept clear of PSA slabs (0.605) so a slab is never taken for the card.
        self.aspect_ratio_range = (0.64, 0.80)
        # Tighter for the line search: lines inside the card (nameplate, frame) can stand
        # in for a weak side and give a quad that's card-like but too short. A card photo
        # with a slight tilt measured 0.74; one with an inner line taken for a side, 0.79.
        self.line_aspect_range = (0.66, 0.77)
        # PSA slab: 3.25 x 5.375 in holder; the 2.5 x 3.5 in card covers about half of it
        self.slab_aspect_range = (0.56, 0.635)
        self.card_in_slab_area = (0.35, 0.65)
        self.expected_aspect_ratio = 0.714  # 2.5 x 3.5 in standard card
        self.border_margin = 0.005  # corners this close to the photo edge mean "cut off"

    async def detect_card(self, image_bytes: bytes) -> Dict[str, Any]:
        """Detect the card; return boundaries, tilt, quality and the deskewed crop."""
        img_array = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
        gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)

        h, w = gray.shape
        scale = min(1.0, self.WORK_SIZE / max(h, w))
        small = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA) if scale < 1 else gray

        found = self._find_quad(small, self.aspect_ratio_range, (self.min_area_ratio, self.max_area_ratio))
        slab = self._find_quad(small, self.slab_aspect_range, (self.min_area_ratio, self.max_area_ratio))

        quad, method = None, ""
        if slab is not None and (found is None or self._area(slab[0]) > self._area(found[0])):
            # The biggest card-like thing is a slab: look for the card inside it
            quad = self._card_in_slab(gray, self._order_corners(slab[0] / scale))
            method = "slab"
        if quad is None and found is not None:
            quad, method = self._order_corners(found[0] / scale), found[1]
            if method == "canny_faint":
                # The faint view also picks up surface texture (marble veins), so its
                # outline can be several pixels off, more than refinement corrects. If
                # the line search finds the same card, its sides are more exact.
                lines = self._quad_from_lines(small, self.line_aspect_range, (self.min_area_ratio, self.max_area_ratio))
                if lines is not None and self._overlap(lines, found[0]) >= 0.9:
                    quad, method = self._order_corners(lines / scale), "canny_faint+lines"
        if quad is None:
            # No closed outline: a card on a light, busy surface (marble, wood grain)
            # often leaves only broken pieces of its edge. Try fitting its sides as lines.
            lines = self._quad_from_lines(small, self.line_aspect_range, (self.min_area_ratio, self.max_area_ratio))
            if lines is not None:
                quad, method = self._order_corners(lines / scale), "lines"
        if quad is None:
            logger.info("[CardDetection] No card-shaped region found")
            return self._failed_detection()

        quad = self._refine_quad(gray, quad)
        crop = self._warp(img_array, quad)
        x, y, bw, bh = cv2.boundingRect(quad.astype(np.int32))
        contour = quad.astype(np.int32).reshape(-1, 1, 2)
        confidence = self._calculate_confidence(contour, img_array)
        quality_score = self._assess_quality(crop, gray)
        logger.info(f"[CardDetection] {method}: card at ({x},{y}) {bw}x{bh}, crop {crop.shape[1]}x{crop.shape[0]}")

        return {
            "detected": True,
            "confidence": float(confidence),
            "boundaries": {"x": int(x), "y": int(y), "width": int(bw), "height": int(bh)},
            "centered_crop": self._image_to_base64(crop),
            "crop_image": crop,  # np.ndarray; internal, never serialized
            "quality_score": float(quality_score),
            "tilt_angle": float(self._tilt_angle(quad)),
            "method": method,
        }

    def _failed_detection(self) -> Dict[str, Any]:
        return {
            "detected": False,
            "confidence": 0.0,
            "boundaries": None,
            "centered_crop": None,
            "crop_image": None,
            "quality_score": 0.0,
            "tilt_angle": 0.0,
        }

    # -- search ---------------------------------------------------------------

    def _binary_views(self, gray: np.ndarray):
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        median = float(np.median(blurred))
        canny = cv2.Canny(blurred, int(max(0, 0.66 * median)), int(min(255, 1.33 * median)))
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        canny = cv2.morphologyEx(canny, cv2.MORPH_CLOSE, kernel, iterations=2)
        yield "canny", canny

        # Fixed low thresholds catch faint edges the median-based ones miss in bright
        # scenes (a white card on a light table, or inside a slab's frosted plastic)
        faint = cv2.morphologyEx(cv2.Canny(blurred, 20, 60), cv2.MORPH_CLOSE, kernel, iterations=2)
        yield "canny_faint", faint

        _, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        otsu = cv2.morphologyEx(otsu, cv2.MORPH_OPEN, kernel, iterations=1)
        yield "otsu", otsu  # light card on dark background
        yield "otsu_inv", cv2.bitwise_not(otsu)  # dark card on light background

    @staticmethod
    def _area(quad: np.ndarray) -> float:
        return float(cv2.contourArea(np.asarray(quad, dtype=np.float32)))

    def _all_quads(self, gray: np.ndarray, aspect_range, area_range):
        """Every quad in any binary view with the given aspect and area (fraction of image) ranges."""
        for method, binary in self._binary_views(gray):
            contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                quad = self._as_quad(contour, gray.shape, aspect_range, area_range)
                if quad is not None:
                    yield quad, method

    def _find_quad(self, gray: np.ndarray, aspect_range, area_range) -> Optional[Tuple[np.ndarray, str]]:
        """The largest matching quad, or None."""
        return max(self._all_quads(gray, aspect_range, area_range), key=lambda q: self._area(q[0]), default=None)

    # -- backup search: the card's sides as straight lines ----------------------

    MAX_LINES = 24  # longest merged lines taken from each edge map; keeps the pairing search small
    MIN_SIDE_SUPPORT = 0.55  # share of each side that must lie on an edge
    MIN_MEAN_SUPPORT = 0.7  # ...and of the four sides together

    def _quad_from_lines(self, gray: np.ndarray, aspect_range, area_range) -> Optional[np.ndarray]:
        """
        The largest card-shaped quad whose four sides lie on straight edges, or None.

        For when no closed outline exists: a light card on a light, busy surface gives
        only broken pieces of its edge, and texture and shadow break the thresholded
        views. Long straight segments are found and merged into lines, pairs of roughly
        parallel lines are combined with a roughly perpendicular pair, and each quad
        must have edges along most of every side (texture rarely lines up like that).
        """
        h, w = gray.shape
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        median = float(np.median(blurred))
        edges = cv2.Canny(blurred, int(max(0, 0.66 * median)), int(min(255, 1.33 * median)))
        # Faint edges too: a light card's weaker sides (light on light) only show up there
        faint = cv2.Canny(blurred, 20, 60)
        # The longest lines from each edge map, so a busy surface's many faint lines
        # can't crowd out the card's strong ones
        lines = []
        for e in (edges, faint):
            segments = cv2.HoughLinesP(e, 1, np.pi / 360, threshold=30,
                                       minLineLength=int(0.12 * min(h, w)), maxLineGap=12)
            if segments is not None:
                lines += self._merge_segments(segments[:, 0])[:self.MAX_LINES]
        if not lines:
            return None
        lines = self._merge_lines(lines)
        # Support is checked against faint edges, within 2 px, since a fitted line can sit
        # a pixel or two off them. Texture rarely runs along a whole straight side.
        support_map = cv2.dilate(faint, np.ones((5, 5), np.uint8)) > 0

        # Roughly parallel pairs far enough apart to be opposite sides of a card
        min_gap = 0.15 * min(h, w)
        pairs = []
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                (t1, r1), (t2, r2) = lines[i][:2], self._align(lines[i][0], *lines[j][:2])
                if abs(t1 - t2) < np.radians(6) and abs(r1 - r2) > min_gap:
                    pairs.append((lines[i], lines[j], (t1 + t2) / 2))

        best, best_area = None, 0.0
        for a in range(len(pairs)):
            for b in range(a + 1, len(pairs)):
                angle = abs((pairs[a][2] - pairs[b][2] + np.pi / 2) % np.pi - np.pi / 2)
                if abs(angle - np.pi / 2) > np.radians(12):  # sides must be near perpendicular
                    continue
                p, q = pairs[a], pairs[b]
                corners = [self._intersect(p[0], q[0]), self._intersect(p[0], q[1]),
                           self._intersect(p[1], q[1]), self._intersect(p[1], q[0])]
                if any(c is None for c in corners):
                    continue
                quad = self._order_corners(np.array(corners, np.float32))
                if not cv2.isContourConvex(quad.reshape(-1, 1, 2)):
                    continue
                area = self._area(quad)
                if area <= best_area or self._check_quad(quad, area, gray.shape, aspect_range, area_range) is None:
                    continue
                support = [self._side_support(support_map, quad[k], quad[(k + 1) % 4]) for k in range(4)]
                if min(support) >= self.MIN_SIDE_SUPPORT and np.mean(support) >= self.MIN_MEAN_SUPPORT:
                    best, best_area = quad, area
        return best

    @staticmethod
    def _line_of(segment) -> Tuple[float, float]:
        """Normal form (theta in [0, pi), rho) of the line through a segment."""
        x1, y1, x2, y2 = (float(v) for v in segment)
        theta = (np.arctan2(y2 - y1, x2 - x1) + np.pi / 2) % np.pi
        return theta, x1 * np.cos(theta) + y1 * np.sin(theta)

    @staticmethod
    def _align(theta_ref: float, theta: float, rho: float) -> Tuple[float, float]:
        """(theta, rho) re-expressed with theta within pi/2 of theta_ref; the same line."""
        if theta - theta_ref > np.pi / 2:
            return theta - np.pi, -rho
        if theta_ref - theta > np.pi / 2:
            return theta + np.pi, -rho
        return theta, rho

    def _merge_segments(self, segments) -> list:
        """Merge segments lying on one line; return (theta, rho, length) lines, longest first."""
        return self._merge_lines(
            [(*self._line_of(s), float(np.hypot(s[2] - s[0], s[3] - s[1]))) for s in segments])

    def _merge_lines(self, lines) -> list:
        """Merge (theta, rho, length) lines that are the same line; longest first."""
        merged = []  # [theta, rho, total length]
        for theta, rho, length in sorted(lines, key=lambda l: -l[2]):
            for line in merged:
                t, r = self._align(line[0], theta, rho)
                if abs(t - line[0]) < np.radians(2) and abs(r - line[1]) < 4:
                    total = line[2] + length
                    line[0] = (line[0] * line[2] + t * length) / total
                    line[1] = (line[1] * line[2] + r * length) / total
                    line[2] = total
                    break
            else:
                merged.append([theta, rho, length])
        return sorted((tuple(m) for m in merged), key=lambda m: -m[2])

    @staticmethod
    def _intersect(l1, l2) -> Optional[np.ndarray]:
        (t1, r1), (t2, r2) = l1[:2], l2[:2]
        a = np.array([[np.cos(t1), np.sin(t1)], [np.cos(t2), np.sin(t2)]])
        if abs(np.linalg.det(a)) < 1e-3:
            return None
        return np.linalg.solve(a, np.array([r1, r2]))

    @staticmethod
    def _side_support(support_map: np.ndarray, p0: np.ndarray, p1: np.ndarray) -> float:
        """Share of the side between p0 and p1 that lies on an edge, leaving out the
        rounded corners at each end."""
        t = np.linspace(0.1, 0.9, 60)
        pts = np.round(p0[None, :] + t[:, None] * (p1 - p0)[None, :]).astype(int)
        h, w = support_map.shape
        inside = (pts[:, 0] >= 0) & (pts[:, 0] < w) & (pts[:, 1] >= 0) & (pts[:, 1] < h)
        if not inside.all():
            return 0.0
        return float(support_map[pts[:, 1], pts[:, 0]].mean())

    def _card_in_slab(self, gray: np.ndarray, slab_quad: np.ndarray) -> Optional[np.ndarray]:
        """Find the card inside a slab; return its corners in photo coordinates, or None."""
        slab_view, matrix = self._warp_with_matrix(gray, slab_quad)
        candidates = sorted(
            (q for q, _ in self._all_quads(slab_view, self.aspect_ratio_range, self.card_in_slab_area)),
            key=self._area, reverse=True,
        )
        if not candidates:
            logger.info("[CardDetection] Slab found but no card inside it")
            return None
        card = candidates[0]
        # The holder's recess around the card is card-shaped and slightly larger. Step inward
        # to a nested quad of nearly the same size (the printed art box is far smaller, ~75%).
        for quad in candidates[1:]:
            ratio = self._area(quad) / self._area(card)
            if 0.88 <= ratio <= 0.995 and self._contains(card, quad):
                card = quad
        inverse = np.linalg.inv(matrix)
        corners = cv2.perspectiveTransform(card.reshape(-1, 1, 2).astype(np.float32), inverse)
        return self._order_corners(corners.reshape(4, 2))

    def _overlap(self, a: np.ndarray, b: np.ndarray) -> float:
        """Intersection over union of two convex quads."""
        a = self._order_corners(a).reshape(-1, 1, 2)
        b = self._order_corners(b).reshape(-1, 1, 2)
        inter, _ = cv2.intersectConvexConvex(a, b)
        union = self._area(a.reshape(4, 2)) + self._area(b.reshape(4, 2)) - inter
        return float(inter / union) if union > 0 else 0.0

    @staticmethod
    def _contains(outer: np.ndarray, inner: np.ndarray) -> bool:
        contour = np.asarray(outer, dtype=np.float32).reshape(-1, 1, 2)
        return all(cv2.pointPolygonTest(contour, (float(x), float(y)), False) >= 0 for x, y in inner)

    def _as_quad(self, contour, shape, aspect_range, area_range) -> Optional[np.ndarray]:
        """Return the contour as 4 corner points if it fits the shape constraints, else None."""
        h, w = shape[:2]
        area = cv2.contourArea(contour)
        if not (area_range[0] * h * w <= area <= area_range[1] * h * w):
            return None

        approx = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            quad = approx.reshape(4, 2).astype(np.float32)
        else:
            # Rounded corners often approximate to 5-8 points; accept if it fills its min-area rectangle
            rect = cv2.minAreaRect(contour)
            rect_area = rect[1][0] * rect[1][1]
            if rect_area <= 0 or area / rect_area < 0.92:
                return None
            quad = cv2.boxPoints(rect).astype(np.float32)
        return self._check_quad(quad, area, shape, aspect_range, area_range)

    def _check_quad(self, quad, area, shape, aspect_range, area_range) -> Optional[np.ndarray]:
        """`quad` if its area, proportions and position fit a card, else None."""
        h, w = shape[:2]
        if not (area_range[0] * h * w <= area <= area_range[1] * h * w):
            return None
        sides = sorted(self._side_lengths(self._order_corners(quad)))
        short, long_ = (sides[0] + sides[1]) / 2, (sides[2] + sides[3]) / 2
        if long_ <= 0 or not (aspect_range[0] <= short / long_ <= aspect_range[1]):
            return None

        margin = self.border_margin * max(h, w)
        if (quad[:, 0].min() < margin or quad[:, 1].min() < margin
                or quad[:, 0].max() > w - 1 - margin or quad[:, 1].max() > h - 1 - margin):
            return None
        return quad

    # -- geometry -------------------------------------------------------------

    @staticmethod
    def _order_corners(pts: np.ndarray) -> np.ndarray:
        """Order 4 points as top-left, top-right, bottom-right, bottom-left."""
        pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
        s = pts.sum(axis=1)
        d = np.diff(pts, axis=1).ravel()
        return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)

    def _refine_quad(self, gray: np.ndarray, quad: np.ndarray) -> np.ndarray:
        """
        Move each side of `quad` (tl, tr, br, bl, full-resolution pixels) onto the card's
        actual edge.

        The search runs on a downscaled image and traces a contour that edge closing has
        blurred, so its corners can be a few pixels off. On a thin border that is enough
        to skew centering. For each side, this finds the outermost strong edge along short
        lines across the rough side, fits a straight line through those points, and
        intersects neighboring lines. A side that can't be refined keeps its rough line;
        if the result strays too far, the rough quad is kept.
        """
        img = cv2.GaussianBlur(gray, (3, 3), 0).astype(np.float32)
        center = quad.mean(axis=0)
        reach = max(4.0, 0.012 * max(self._side_lengths(quad)))  # how far off the rough side may be
        step = 0.5
        offsets = np.arange(reach, -reach - step / 2, -step, dtype=np.float32)  # outside -> inside
        along = np.linspace(0.12, 0.88, 60, dtype=np.float32)  # middle of each side, clear of rounded corners

        lines = []
        for i in range(4):
            p0, p1 = quad[i], quad[(i + 1) % 4]
            direction = (p1 - p0) / max(1e-6, float(np.linalg.norm(p1 - p0)))
            normal = np.array([-direction[1], direction[0]], dtype=np.float32)
            if np.dot((p0 + p1) / 2 - center, normal) < 0:
                normal = -normal  # point away from the card
            base = p0[None, :] + along[:, None] * (p1 - p0)[None, :]
            samples = base[:, None, :] + offsets[None, :, None] * normal[None, None, :]
            profiles = cv2.remap(img, samples[..., 0], samples[..., 1], cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REPLICATE)
            grads = np.abs(np.diff(profiles, axis=1))

            points = []
            for b, g in zip(base, grads):
                peak = float(g.max())
                if peak < 12:  # no clear edge on this line
                    continue
                k = int(np.argmax(g >= 0.5 * peak))  # outermost strong edge
                while k + 1 < len(g) and g[k + 1] > g[k]:
                    k += 1
                offset = offsets[k] - step / 2
                if 0 < k < len(g) - 1:  # sub-pixel peak
                    denom = g[k - 1] - 2 * g[k] + g[k + 1]
                    if denom < 0:
                        offset -= step * 0.5 * (g[k - 1] - g[k + 1]) / denom
                points.append(b + offset * normal)

            if len(points) < 15:
                lines.append((p0, direction))
                continue
            vx, vy, x0, y0 = cv2.fitLine(np.array(points, np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
            lines.append((np.array([x0, y0], np.float32), np.array([vx, vy], np.float32)))

        refined = []
        for i in range(4):
            (a, da), (b, db) = lines[i - 1], lines[i]  # corner i joins side i-1 and side i
            cross = da[0] * db[1] - da[1] * db[0]
            if abs(cross) < 1e-3:
                return quad
            t = ((b[0] - a[0]) * db[1] - (b[1] - a[1]) * db[0]) / cross
            refined.append(a + t * da)
        refined = np.array(refined, dtype=np.float32)
        if np.max(np.linalg.norm(refined - quad, axis=1)) > 2 * reach:
            return quad
        return refined

    @staticmethod
    def _side_lengths(quad: np.ndarray):
        return [float(np.linalg.norm(quad[i] - quad[(i + 1) % 4])) for i in range(4)]

    def _warp(self, image: np.ndarray, quad: np.ndarray) -> np.ndarray:
        """Perspective-correct the card into an upright (portrait) rectangle."""
        return self._warp_with_matrix(image, quad)[0]

    def _warp_with_matrix(self, image: np.ndarray, quad: np.ndarray):
        """Warp `quad` (ordered tl, tr, br, bl) to a portrait rectangle; also return the transform."""
        top, right, bottom, left = self._side_lengths(quad)
        if max(top, bottom) > max(left, right):
            # Landscape: start from bottom-left so the result is rotated 90 degrees clockwise
            quad = np.roll(quad, 1, axis=0)
            top, right, bottom, left = self._side_lengths(quad)
        width, height = int(round(max(top, bottom))), int(round(max(left, right)))
        dst = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype=np.float32)
        matrix = cv2.getPerspectiveTransform(quad.astype(np.float32), dst)
        return cv2.warpPerspective(image, matrix, (width, height)), matrix

    @staticmethod
    def _tilt_angle(quad: np.ndarray) -> float:
        """Angle of the card's top edge from horizontal, in degrees (-45..45)."""
        dx, dy = quad[1] - quad[0]
        angle = float(np.degrees(np.arctan2(dy, dx)))
        return (angle + 45) % 90 - 45

    # -- scoring helpers ------------------------------------------------------

    def _calculate_confidence(self, contour, image: np.ndarray) -> float:
        """
        Calculate confidence score based on contour properties
        """
        try:
            area = cv2.contourArea(contour)
            img_area = image.shape[0] * image.shape[1]
            
            # Area-based confidence
            area_ratio = area / img_area
            area_confidence = min(1.0, area_ratio / 0.5)
            
            # Solidity (area / convex area)
            hull = cv2.convexHull(contour)
            hull_area = cv2.contourArea(hull)
            solidity = area / hull_area if hull_area > 0 else 0
            
            # Aspect ratio confidence (closer to expected ratio is better)
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = min(w, h) / max(w, h) if max(w, h) > 0 else 0
            aspect_score = 1.0 - min(1.0, abs(aspect_ratio - self.expected_aspect_ratio) / self.expected_aspect_ratio)

            # Combined confidence
            confidence = (area_confidence * 0.5 + solidity * 0.3 + aspect_score * 0.2)
            return min(1.0, confidence)
        except:
            return 0.5
    
    def _assess_quality(self, card_image: np.ndarray, original_gray: np.ndarray) -> float:
        """
        Assess image quality for card analysis
        """
        try:
            # Sharpness score using Laplacian variance
            laplacian_var = cv2.Laplacian(card_image, cv2.CV_64F).var()
            sharpness = min(1.0, laplacian_var / 500)
            
            # Brightness score
            if len(card_image.shape) == 3:
                brightness = np.mean(card_image) / 255.0
            else:
                brightness = np.mean(card_image) / 255.0
            
            # Ideal brightness around 0.5
            brightness_score = 1.0 - abs(0.5 - brightness)
            
            # Contrast score
            contrast = np.std(card_image)
            contrast_score = min(1.0, contrast / 100)
            
            # Combined quality
            quality = (sharpness * 0.4 + brightness_score * 0.3 + contrast_score * 0.3)
            return float(quality)
        except:
            return 0.5
    
    def _image_to_base64(self, image: np.ndarray) -> str:
        """Convert numpy image to base64 string"""
        try:
            # Convert to PIL Image
            if len(image.shape) == 3 and image.shape[2] == 3:
                pil_image = Image.fromarray(image, 'RGB')
            else:
                pil_image = Image.fromarray(image)
            
            # Save to bytes
            buffer = io.BytesIO()
            pil_image.save(buffer, format='JPEG', quality=85)
            buffer.seek(0)
            
            # Encode to base64
            b64 = base64.b64encode(buffer.getvalue()).decode()
            return b64
        except Exception as e:
            logger.error(f"Image encoding failed: {str(e)}")
            return ""
