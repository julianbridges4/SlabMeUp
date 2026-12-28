import React, { useState } from "react";
import {
  View,
  Text,
  Image,
  StyleSheet,
  Pressable,
  ScrollView,
  useWindowDimensions,
} from "react-native";
import { type Card } from "../context/CardContext";
import { DefectCoord } from "../context/CardContext";

type DefectCategory = "surface" | "centering" | "corners" | "edges";

interface CardDefectViewerProps {
  card: Card;
  onClose?: () => void;
}

/**
 * CardDefectViewer: Display card image with AI-detected defects
 * Allows user to select different defect categories and see highlights
 */
const CardDefectViewer: React.FC<CardDefectViewerProps> = ({ card, onClose }) => {
  const [selectedCategory, setSelectedCategory] = useState<DefectCategory>(
    "surface"
  );
  const { width: windowWidth } = useWindowDimensions();
  const analysis = card.aiAnalysis;

  const imageUri = card.cropUri ?? card.photoUri;
  if (!imageUri) {
    return (
      <View style={styles.container}>
        <Text style={styles.errorText}>No image available</Text>
      </View>
    );
  }

  if (!analysis) {
    return (
      <View style={styles.container}>
        <Text style={styles.errorText}>No AI analysis data available</Text>
      </View>
    );
  }

  // Positions are fractions of the card crop. Older saved analyses (photo pixels,
  // no crop) can't be placed, so their overlays are hidden.
  const hasPositions =
    analysis.coordinates === "crop-fraction" && !!card.cropUri;
  const imageWidth = Math.min(windowWidth - 32, 400);
  const imageHeight = imageWidth / (analysis.cropAspectRatio ?? 2.5 / 3.5);

  const outOfTen = (value: number | null | undefined) =>
    typeof value === "number" ? `${(value * 10).toFixed(1)}/10` : "Not assessed";

  // Render surface defects (scratches and creases) as boxes
  const renderDefectBoxes = () => {
    const { scratches, creases } = analysis.surfaceDefects;
    const allDefects: (DefectCoord & { type: "scratch" | "crease" })[] = [
      ...scratches.map((s) => ({ ...s, type: "scratch" as const })),
      ...creases.map((c) => ({ ...c, type: "crease" as const })),
    ];

    return (
      <View style={[styles.overlayContainer, { width: imageWidth, height: imageHeight }]}>
        {allDefects.map((defect, idx) => {
          // Calculate box dimensions and position
          const boxSize = 40; // Size of the box around defect
          const left = Math.max(0, defect.x * imageWidth - boxSize / 2);
          const top = Math.max(0, defect.y * imageHeight - boxSize / 2);

          return (
            <View
              key={idx}
              style={[
                styles.defectBox,
                {
                  left,
                  top,
                  width: boxSize,
                  height: boxSize,
                  borderColor:
                    defect.type === "scratch"
                      ? "#ff6b6b" // Red for scratches
                      : "#ffa94d", // Orange for creases
                },
              ]}
            >
              <Text style={styles.defectLabel}>
                {defect.type === "scratch" ? "S" : "C"}
              </Text>
            </View>
          );
        })}
      </View>
    );
  };

  // Render centering guide lines
  const renderCenteringGuides = () => {
    if (analysis.centering.score === null) {
      return null;
    }

    const { left, right, top, bottom } = analysis.centering;
    const scaledLeft = left * imageWidth;
    const scaledRight = right * imageWidth;
    const scaledTop = top * imageHeight;
    const scaledBottom = bottom * imageHeight;

    return (
      <View style={[styles.overlayContainer, { width: imageWidth, height: imageHeight }]}>
        {/* Left margin line */}
        <View
          style={[
            styles.centerLine,
            {
              width: 2,
              height: imageHeight,
              left: scaledLeft,
              top: 0,
            },
          ]}
        />
        {/* Right margin line */}
        <View
          style={[
            styles.centerLine,
            {
              width: 2,
              height: imageHeight,
              left: imageWidth - scaledRight,
              top: 0,
            },
          ]}
        />
        {/* Top margin line */}
        <View
          style={[
            styles.centerLine,
            {
              width: imageWidth,
              height: 2,
              left: 0,
              top: scaledTop,
            },
          ]}
        />
        {/* Bottom margin line */}
        <View
          style={[
            styles.centerLine,
            {
              width: imageWidth,
              height: 2,
              left: 0,
              bottom: scaledBottom,
            },
          ]}
        />

        {/* Left border width indicator */}
        <View
          style={[
            styles.borderIndicator,
            {
              width: scaledLeft,
              height: 4,
              left: 0,
              top: scaledTop - 10,
              backgroundColor: "#51cf66",
              opacity: 0.4,
            },
          ]}
        />

        {/* Right border width indicator */}
        <View
          style={[
            styles.borderIndicator,
            {
              width: scaledRight,
              height: 4,
              right: 0,
              top: scaledTop - 10,
              backgroundColor: "#51cf66",
              opacity: 0.4,
            },
          ]}
        />

        {/* Top border height indicator */}
        <View
          style={[
            styles.borderIndicator,
            {
              width: 4,
              height: scaledTop,
              left: scaledLeft - 10,
              top: 0,
              backgroundColor: "#51cf66",
              opacity: 0.4,
            },
          ]}
        />

        {/* Bottom border height indicator */}
        <View
          style={[
            styles.borderIndicator,
            {
              width: 4,
              height: scaledBottom,
              left: scaledLeft - 10,
              bottom: 0,
              backgroundColor: "#51cf66",
              opacity: 0.4,
            },
          ]}
        />

        {/* Center reference point */}
        <View style={[styles.centerMarker, { left: imageWidth / 2 - 5, top: imageHeight / 2 - 5 }]} />
      </View>
    );
  };

  // Render corner regions
  const renderCornerHighlights = () => {
    const cornerSize = Math.max(50, imageWidth * 0.2);

    return (
      <View style={[styles.overlayContainer, { width: imageWidth, height: imageHeight }]}>
        {/* Top-left */}
        <View
          style={[
            styles.cornerRegion,
            { left: 0, top: 0, width: cornerSize, height: cornerSize },
          ]}
        />
        {/* Top-right */}
        <View
          style={[
            styles.cornerRegion,
            { right: 0, top: 0, width: cornerSize, height: cornerSize },
          ]}
        />
        {/* Bottom-left */}
        <View
          style={[
            styles.cornerRegion,
            { left: 0, bottom: 0, width: cornerSize, height: cornerSize },
          ]}
        />
        {/* Bottom-right */}
        <View
          style={[
            styles.cornerRegion,
            { right: 0, bottom: 0, width: cornerSize, height: cornerSize },
          ]}
        />
      </View>
    );
  };

  // Render edge regions
  const renderEdgeHighlights = () => {
    const edgeBand = Math.max(30, imageWidth * 0.08);

    return (
      <View style={[styles.overlayContainer, { width: imageWidth, height: imageHeight }]}>
        {/* Top edge */}
        <View
          style={[
            styles.edgeRegion,
            { left: 0, top: 0, width: imageWidth, height: edgeBand },
          ]}
        />
        {/* Bottom edge */}
        <View
          style={[
            styles.edgeRegion,
            { left: 0, bottom: 0, width: imageWidth, height: edgeBand },
          ]}
        />
        {/* Left edge */}
        <View
          style={[
            styles.edgeRegion,
            { left: 0, top: edgeBand, width: edgeBand, height: imageHeight - edgeBand * 2 },
          ]}
        />
        {/* Right edge */}
        <View
          style={[
            styles.edgeRegion,
            { right: 0, top: edgeBand, width: edgeBand, height: imageHeight - edgeBand * 2 },
          ]}
        />
      </View>
    );
  };

  // Render overlay based on selected category
  const renderOverlay = () => {
    if (!hasPositions) return null;
    switch (selectedCategory) {
      case "surface":
        return renderDefectBoxes();
      case "centering":
        return renderCenteringGuides();
      case "corners":
        return renderCornerHighlights();
      case "edges":
        return renderEdgeHighlights();
      default:
        return null;
    }
  };

  const renderCategoryButtons = () => {
    const categories: {
      key: DefectCategory;
      label: string;
      icon: string;
    }[] = [
      { key: "surface", label: "Surface", icon: "🔍" },
      { key: "centering", label: "Centering", icon: "⊕" },
      { key: "corners", label: "Corners", icon: "⬜" },
      { key: "edges", label: "Edges", icon: "▬" },
    ];

    return (
      <View style={styles.categoryButtonsContainer}>
        {categories.map((cat) => (
          <Pressable
            key={cat.key}
            style={[
              styles.categoryButton,
              selectedCategory === cat.key && styles.categoryButtonActive,
            ]}
            onPress={() => setSelectedCategory(cat.key)}
          >
            <Text
              style={[
                styles.categoryButtonText,
                selectedCategory === cat.key &&
                  styles.categoryButtonTextActive,
              ]}
            >
              {cat.icon} {cat.label}
            </Text>
          </Pressable>
        ))}
      </View>
    );
  };

  const renderSurfaceDefects = () => {
    const { scratches, creases, conditionScore, damagePercentage } =
      analysis.surfaceDefects;
    const totalDefects = scratches.length + creases.length;

    return (
      <View style={styles.defectPanel}>
        <Text style={styles.defectPanelTitle}>Surface Condition</Text>

        <View style={styles.scoreContainer}>
          <View style={styles.scoreRow}>
            <Text style={styles.scoreLabel}>Condition Score:</Text>
            <Text style={styles.scoreValue}>
              {(conditionScore * 100).toFixed(0)}/100
            </Text>
          </View>
          <View style={styles.scoreRow}>
            <Text style={styles.scoreLabel}>Damage:</Text>
            <Text style={styles.scoreValue}>
              {damagePercentage.toFixed(1)}%
            </Text>
          </View>
        </View>

        {totalDefects > 0 && (
          <View style={styles.defectList}>
            <Text style={styles.defectListTitle}>Detected Defects:</Text>

            {scratches.length > 0 && (
              <View style={styles.defectSection}>
                <Text style={styles.defectSectionTitle}>
                  Scratches ({scratches.length})
                </Text>
                {scratches.map((scratch, idx) => (
                  <View key={idx} style={styles.defectItem}>
                    <Text style={styles.defectItemText}>
                      • Severity: {(scratch.severity * 100).toFixed(0)}%{" "}
                      {scratch.length
                        ? `| Length: ${(scratch.length * 100).toFixed(0)}% of card width`
                        : ""}
                    </Text>
                  </View>
                ))}
              </View>
            )}

            {creases.length > 0 && (
              <View style={styles.defectSection}>
                <Text style={styles.defectSectionTitle}>
                  Creases ({creases.length})
                </Text>
                {creases.map((crease, idx) => (
                  <View key={idx} style={styles.defectItem}>
                    <Text style={styles.defectItemText}>
                      • Severity: {(crease.severity * 100).toFixed(0)}%{" "}
                      {crease.width
                        ? `| Width: ${(crease.width * 100).toFixed(0)}% of card width`
                        : ""}
                    </Text>
                  </View>
                ))}
              </View>
            )}
          </View>
        )}

        {totalDefects === 0 && (
          <Text style={styles.noDefectsText}>✓ No major surface defects detected</Text>
        )}
      </View>
    );
  };

  const renderCenteringInfo = () => {
    const { left, right, top, bottom, score, h_centering, v_centering } = analysis.centering;
    const hCentering = h_centering ?? score;
    const vCentering = v_centering ?? score;
    // Each side's share of its pair, e.g. 38 / 62
    const split = (a: number, b: number) =>
      a + b > 0 ? Math.round((100 * a) / (a + b)) : 0;

    if (score === null) {
      return (
        <View style={styles.defectPanel}>
          <Text style={styles.defectPanelTitle}>Centering</Text>
          <Text style={styles.noDefectsText}>
            Not assessed: no even border was found. Full-bleed cards can&apos;t be
            measured this way.
          </Text>
        </View>
      );
    }

    return (
      <View style={styles.defectPanel}>
        <Text style={styles.defectPanelTitle}>✨ PSA-Style Centering Analysis</Text>

        <View style={styles.scoreContainer}>
          <View style={styles.scoreRow}>
            <Text style={styles.scoreLabel}>Overall Centering:</Text>
            <Text style={styles.scoreValue}>
              {outOfTen(score)}
            </Text>
          </View>
        </View>

        {/* Centering Breakdown */}
        <View style={styles.centeringBreakdown}>
          <View style={styles.breakdownRow}>
            <View style={styles.breakdownItem}>
              <Text style={styles.breakdownLabel}>Horizontal</Text>
              <View style={styles.scoreBar}>
                <View
                  style={[
                    styles.scoreBarFill,
                    { width: `${(hCentering ?? 0) * 100}%` },
                  ]}
                />
              </View>
              <Text style={styles.breakdownValue}>
                {outOfTen(hCentering)}
              </Text>
            </View>

            <View style={styles.breakdownItem}>
              <Text style={styles.breakdownLabel}>Vertical</Text>
              <View style={styles.scoreBar}>
                <View
                  style={[
                    styles.scoreBarFill,
                    { width: `${(vCentering ?? 0) * 100}%` },
                  ]}
                />
              </View>
              <Text style={styles.breakdownValue}>
                {outOfTen(vCentering)}
              </Text>
            </View>
          </View>
        </View>

        <View style={styles.centeringDetails}>
          <Text style={styles.detailsTitle}>Border split (%):</Text>

          <View style={styles.borderGrid}>
            <View style={styles.borderRow}>
              <View style={styles.borderCell}>
                <Text style={styles.borderCellLabel}>Top</Text>
                <Text style={styles.borderCellValue}>
                  {split(top, bottom)}
                </Text>
              </View>
            </View>

            <View style={styles.borderRow}>
              <View style={styles.borderCell}>
                <Text style={styles.borderCellLabel}>Left</Text>
                <Text style={styles.borderCellValue}>
                  {split(left, right)}
                </Text>
              </View>
              <Text style={styles.cardIcon}>🎴</Text>
              <View style={styles.borderCell}>
                <Text style={styles.borderCellLabel}>Right</Text>
                <Text style={styles.borderCellValue}>
                  {split(right, left)}
                </Text>
              </View>
            </View>

            <View style={styles.borderRow}>
              <View style={styles.borderCell}>
                <Text style={styles.borderCellLabel}>Bottom</Text>
                <Text style={styles.borderCellValue}>
                  {split(bottom, top)}
                </Text>
              </View>
            </View>
          </View>

          <View style={styles.centeringTip}>
            <Text style={styles.tipText}>
              🎯 PSA Centering: Measures balance of the printed image within the card borders. 
              Perfectly centered cards have equal margins on opposite sides.
            </Text>
          </View>
        </View>
      </View>
    );
  };

  const renderCornerInfo = () => {
    const { corner_score } = analysis.edgeCorner;

    return (
      <View style={styles.defectPanel}>
        <Text style={styles.defectPanelTitle}>Corner Quality</Text>

        <View style={styles.scoreContainer}>
          <View style={styles.scoreRow}>
            <Text style={styles.scoreLabel}>Corner Score:</Text>
            <Text style={styles.scoreValue}>
              {outOfTen(corner_score)}
            </Text>
          </View>
        </View>

        <View style={styles.cornerGrid}>
          <View style={styles.cornerRow}>
            <View style={[styles.cornerCell, styles.cornerCellTL]}>
              <Text style={styles.cornerLabel}>TL</Text>
            </View>
            <View style={[styles.cornerCell, styles.cornerCellTR]}>
              <Text style={styles.cornerLabel}>TR</Text>
            </View>
          </View>

          <View style={styles.cornerRow}>
            <View style={[styles.cornerCell, styles.cornerCellBL]}>
              <Text style={styles.cornerLabel}>BL</Text>
            </View>
            <View style={[styles.cornerCell, styles.cornerCellBR]}>
              <Text style={styles.cornerLabel}>BR</Text>
            </View>
          </View>
        </View>

        <Text style={styles.cornerInfo}>
          Sharpness and cleanliness of all four corners are evaluated.
        </Text>
      </View>
    );
  };

  const renderEdgeInfo = () => {
    const { edge_score } = analysis.edgeCorner;

    return (
      <View style={styles.defectPanel}>
        <Text style={styles.defectPanelTitle}>Edge Quality</Text>

        <View style={styles.scoreContainer}>
          <View style={styles.scoreRow}>
            <Text style={styles.scoreLabel}>Edge Score:</Text>
            <Text style={styles.scoreValue}>
              {outOfTen(edge_score)}
            </Text>
          </View>
        </View>

        <View style={styles.edgeVisualization}>
          <View style={[styles.edgeSide, styles.edgeTop]}>
            <Text style={styles.edgeLabel}>Top Edge</Text>
          </View>
          <View style={styles.edgeMiddle}>
            <View style={[styles.edgeSide, styles.edgeLeft]}>
              <Text style={styles.edgeLabelVertical}>Left</Text>
            </View>
            <Text style={{ fontSize: 32, color: "#51cf66" }}>🎴</Text>
            <View style={[styles.edgeSide, styles.edgeRight]}>
              <Text style={styles.edgeLabelVertical}>Right</Text>
            </View>
          </View>
          <View style={[styles.edgeSide, styles.edgeBottom]}>
            <Text style={styles.edgeLabel}>Bottom Edge</Text>
          </View>
        </View>

        <Text style={styles.edgeInfo}>
          All edges are evaluated for wear, chipping, and overall condition.
        </Text>
      </View>
    );
  };

  const renderDefectInfo = () => {
    switch (selectedCategory) {
      case "surface":
        return renderSurfaceDefects();
      case "centering":
        return renderCenteringInfo();
      case "corners":
        return renderCornerInfo();
      case "edges":
        return renderEdgeInfo();
      default:
        return null;
    }
  };

  return (
    <View style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.headerTitle}>Defect Analysis</Text>
          {card.cardName && (
            <Text style={styles.headerSubtitle}>{card.cardName}</Text>
          )}
        </View>
        {onClose && (
          <Pressable onPress={onClose}>
            <Text style={styles.closeButton}>✕</Text>
          </Pressable>
        )}
      </View>

      <ScrollView style={styles.content} showsVerticalScrollIndicator={true}>
        {/* Card Image */}
        <View style={styles.cardImageContainer}>
          <Image
            source={{ uri: imageUri }}
            style={{
              width: imageWidth,
              height: imageHeight,
              borderRadius: 8,
              borderWidth: 1,
              borderColor: "#333",
            }}
          />

          {/* Visual Overlay for Defects/Guides */}
          {renderOverlay()}

          {!hasPositions && (
            <View style={styles.overlayIndicator}>
              <Text style={styles.overlayIndicatorText}>
                Re-scan this card to see where defects are
              </Text>
            </View>
          )}

          {/* Defect Overlay Indicator */}
          {hasPositions &&
            selectedCategory === "surface" &&
            card.aiAnalysis?.surfaceDefects &&
            (card.aiAnalysis.surfaceDefects.scratches.length > 0 ||
              card.aiAnalysis.surfaceDefects.creases.length > 0) && (
              <View style={styles.overlayIndicator}>
                <Text style={styles.overlayIndicatorText}>
                  👁️ {card.aiAnalysis.surfaceDefects.scratches.length +
                    card.aiAnalysis.surfaceDefects.creases.length}{" "}
                  defects detected
                </Text>
              </View>
            )}
        </View>

        {/* Category Selection */}
        {renderCategoryButtons()}

        {/* Defect Information */}
        {renderDefectInfo()}
      </ScrollView>
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#0a0a0a",
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    paddingHorizontal: 16,
    paddingVertical: 12,
    paddingTop: 48,
    borderBottomWidth: 1,
    borderBottomColor: "#333",
  },
  headerTitle: {
    color: "#fff",
    fontSize: 18,
    fontWeight: "600",
  },
  headerSubtitle: {
    color: "#999",
    fontSize: 12,
    marginTop: 4,
  },
  closeButton: {
    color: "#999",
    fontSize: 24,
    padding: 8,
    marginTop: -8,
  },
  content: {
    flex: 1,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  cardImageContainer: {
    alignItems: "center",
    marginBottom: 16,
  },
  overlayIndicator: {
    position: "absolute",
    bottom: 8,
    left: 8,
    backgroundColor: "rgba(255, 107, 107, 0.9)",
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
  },
  overlayIndicatorText: {
    color: "#fff",
    fontSize: 12,
    fontWeight: "600",
  },
  overlayContainer: {
    position: "absolute",
    top: 0,
    left: 0,
  },
  defectBox: {
    position: "absolute",
    borderWidth: 2,
    borderRadius: 4,
    justifyContent: "center",
    alignItems: "center",
  },
  defectLabel: {
    color: "#fff",
    fontSize: 12,
    fontWeight: "bold",
    backgroundColor: "rgba(0, 0, 0, 0.6)",
    paddingHorizontal: 4,
    paddingVertical: 2,
    borderRadius: 2,
  },
  centerLine: {
    position: "absolute",
    backgroundColor: "#51cf66",
    opacity: 0.6,
  },
  centerMarker: {
    position: "absolute",
    width: 10,
    height: 10,
    borderWidth: 2,
    borderColor: "#51cf66",
    borderRadius: 5,
  },
  borderIndicator: {
    position: "absolute",
    borderRadius: 2,
  },
  cornerRegion: {
    position: "absolute",
    borderWidth: 2,
    borderColor: "#51cf66",
    backgroundColor: "rgba(81, 207, 102, 0.1)",
  },
  edgeRegion: {
    position: "absolute",
    borderWidth: 2,
    borderColor: "#ffa94d",
    backgroundColor: "rgba(255, 169, 77, 0.1)",
  },
  categoryButtonsContainer: {
    flexDirection: "row",
    marginBottom: 16,
    gap: 8,
  },
  categoryButton: {
    flex: 1,
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderRadius: 6,
    backgroundColor: "#1a1a1a",
    borderWidth: 1,
    borderColor: "#333",
  },
  categoryButtonActive: {
    backgroundColor: "#51cf66",
    borderColor: "#51cf66",
  },
  categoryButtonText: {
    color: "#999",
    fontSize: 11,
    fontWeight: "600",
    textAlign: "center",
  },
  categoryButtonTextActive: {
    color: "#000",
  },
  defectPanel: {
    backgroundColor: "#1a1a1a",
    borderRadius: 8,
    padding: 14,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: "#333",
  },
  defectPanelTitle: {
    color: "#51cf66",
    fontSize: 14,
    fontWeight: "600",
    marginBottom: 12,
  },
  scoreContainer: {
    marginBottom: 12,
  },
  scoreRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 6,
    paddingHorizontal: 8,
    paddingVertical: 4,
    backgroundColor: "#0a0a0a",
    borderRadius: 4,
  },
  scoreLabel: {
    color: "#999",
    fontSize: 12,
  },
  scoreValue: {
    color: "#51cf66",
    fontSize: 12,
    fontWeight: "600",
  },
  defectList: {
    backgroundColor: "#0a0a0a",
    borderRadius: 4,
    padding: 8,
    marginTop: 8,
  },
  defectListTitle: {
    color: "#fff",
    fontSize: 12,
    fontWeight: "600",
    marginBottom: 8,
  },
  defectSection: {
    marginBottom: 10,
  },
  defectSectionTitle: {
    color: "#ff6b6b",
    fontSize: 11,
    fontWeight: "600",
    marginBottom: 4,
  },
  defectItem: {
    marginLeft: 8,
    marginBottom: 4,
  },
  defectItemText: {
    color: "#ccc",
    fontSize: 10,
  },
  noDefectsText: {
    color: "#51cf66",
    fontSize: 12,
    fontWeight: "500",
    textAlign: "center",
    paddingVertical: 8,
    backgroundColor: "rgba(81, 207, 102, 0.1)",
    borderRadius: 4,
  },
  errorText: {
    color: "#ff6b6b",
    fontSize: 14,
    textAlign: "center",
    marginTop: 20,
  },
  // Centering
  centeringDetails: {
    backgroundColor: "#0a0a0a",
    borderRadius: 4,
    padding: 12,
  },
  detailsTitle: {
    color: "#fff",
    fontSize: 12,
    fontWeight: "600",
    marginBottom: 10,
  },
  centeringBreakdown: {
    backgroundColor: "#0a0a0a",
    borderRadius: 4,
    padding: 12,
    marginBottom: 12,
  },
  breakdownRow: {
    flexDirection: "row",
    gap: 16,
  },
  breakdownItem: {
    flex: 1,
    gap: 8,
  },
  breakdownLabel: {
    color: "#999",
    fontSize: 11,
    fontWeight: "600",
  },
  scoreBar: {
    height: 8,
    backgroundColor: "#1a1a1a",
    borderRadius: 4,
    overflow: "hidden",
    borderWidth: 1,
    borderColor: "#333",
  },
  scoreBarFill: {
    height: "100%",
    backgroundColor: "#51cf66",
    borderRadius: 4,
  },
  breakdownValue: {
    color: "#51cf66",
    fontSize: 11,
    fontWeight: "600",
    textAlign: "center",
  },
  borderGrid: {
    marginBottom: 12,
  },
  borderRow: {
    justifyContent: "center",
    alignItems: "center",
    marginBottom: 8,
    flexDirection: "row",
    gap: 8,
  },
  borderCell: {
    backgroundColor: "#1a1a1a",
    borderRadius: 4,
    padding: 6,
    minWidth: 50,
    alignItems: "center",
  },
  borderCellLabel: {
    color: "#999",
    fontSize: 10,
  },
  borderCellValue: {
    color: "#51cf66",
    fontSize: 12,
    fontWeight: "600",
    marginTop: 2,
  },
  cardIcon: {
    fontSize: 28,
  },
  centeringTip: {
    backgroundColor: "#51cf66",
    opacity: 0.1,
    borderRadius: 4,
    padding: 8,
  },
  tipText: {
    color: "#51cf66",
    fontSize: 10,
    fontStyle: "italic",
  },
  // Corners
  cornerGrid: {
    backgroundColor: "#0a0a0a",
    borderRadius: 4,
    padding: 16,
    marginVertical: 12,
  },
  cornerRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 12,
    gap: 12,
  },
  cornerCell: {
    flex: 1,
    height: 60,
    borderRadius: 4,
    justifyContent: "center",
    alignItems: "center",
    borderWidth: 2,
  },
  cornerCellTL: {
    borderColor: "#51cf66",
  },
  cornerCellTR: {
    borderColor: "#51cf66",
  },
  cornerCellBL: {
    borderColor: "#51cf66",
  },
  cornerCellBR: {
    borderColor: "#51cf66",
  },
  cornerLabel: {
    color: "#51cf66",
    fontSize: 14,
    fontWeight: "600",
  },
  cornerInfo: {
    color: "#999",
    fontSize: 11,
    textAlign: "center",
    marginTop: 8,
  },
  // Edges
  edgeVisualization: {
    backgroundColor: "#0a0a0a",
    borderRadius: 4,
    padding: 16,
    marginVertical: 12,
    alignItems: "center",
  },
  edgeMiddle: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
    marginVertical: 12,
  },
  edgeSide: {
    borderWidth: 2,
    borderColor: "#51cf66",
    borderRadius: 4,
    padding: 8,
    justifyContent: "center",
    alignItems: "center",
  },
  edgeTop: {
    width: 140,
    height: 40,
    marginBottom: 12,
  },
  edgeBottom: {
    width: 140,
    height: 40,
    marginTop: 12,
  },
  edgeLeft: {
    width: 50,
    height: 60,
  },
  edgeRight: {
    width: 50,
    height: 60,
  },
  edgeLabel: {
    color: "#51cf66",
    fontSize: 10,
    fontWeight: "600",
  },
  edgeLabelVertical: {
    color: "#51cf66",
    fontSize: 10,
    fontWeight: "600",
  },
  edgeInfo: {
    color: "#999",
    fontSize: 11,
    textAlign: "center",
    marginTop: 8,
  },
});

export default CardDefectViewer;
