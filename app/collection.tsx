import ConfirmModal from "@/src/components/ConfirmModal";
import CardDefectViewer from "@/src/components/CardDefectViewer";
import InlineNotice from "@/src/components/InlineNotice";
import { CardContext, type Card } from "@/src/context/CardContext";
import React, { useContext, useEffect, useRef, useState } from "react";
import {
  Animated,
  FlatList,
  Image,
  Modal,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
  useWindowDimensions,
} from "react-native";
import {
  GestureHandlerRootView,
  PanGestureHandler,
  PinchGestureHandler,
  State,
} from "react-native-gesture-handler";

export default function CollectionScreen() {
  const { cards, loadCards, removeCard, loading } = useContext(CardContext);
  const { width: windowWidth } = useWindowDimensions();

  // Create responsive styles based on window dimensions
  const getResponsiveStyles = () => {
    const isSmallScreen = windowWidth < 375;
    const padding = isSmallScreen ? 10 : 12;
    const imageWidth = Math.min(windowWidth * 0.2, 80);
    const imageHeight = imageWidth * 1.5;

    return {
      padding,
      imageWidth,
      imageHeight,
      cardNameFontSize: Math.max(12, windowWidth / 35),
      cardInfoFontSize: Math.max(11, windowWidth / 40),
      deleteButtonSize: Math.max(36, windowWidth * 0.08),
    };
  };

  const responsive = getResponsiveStyles();
  const [zoomedImageUri, setZoomedImageUri] = useState<string | null>(null);
  const [zoomScale, setZoomScale] = useState(1);
  const animatedScale = useRef(new Animated.Value(1)).current;
  const animatedPanX = useRef(new Animated.Value(0)).current;
  const animatedPanY = useRef(new Animated.Value(0)).current;
  const lastScaleRef = useRef(1);
  const lastPanRef = useRef({ x: 0, y: 0 });
  const containerDimensionsRef = useRef({ x: 0, y: 0, width: 0, height: 0 });

  // Handle pinch gesture (zoom)
  const onPinchEvent = Animated.event(
    [
      {
        nativeEvent: { scale: animatedScale },
      },
    ],
    { useNativeDriver: false },
  );

  const onPinchHandlerStateChange = (event: any) => {
    if (event.nativeEvent.oldState === State.ACTIVE) {
      // Pinch ended - clamp scale between 1 and 4
      const newScale = Math.max(1, Math.min(4, event.nativeEvent.scale));
      setZoomScale(newScale);
      lastScaleRef.current = newScale;

      // Reset pan if zoomed out to 1x
      if (newScale === 1) {
        animatedPanX.setValue(0);
        animatedPanY.setValue(0);
        lastPanRef.current = { x: 0, y: 0 };
      }
    }
  };

  // Handle pan gesture (drag)
  const onPanEvent = Animated.event(
    [
      {
        nativeEvent: {
          translationX: animatedPanX,
          translationY: animatedPanY,
        },
      },
    ],
    { useNativeDriver: false },
  );

  const onPanHandlerStateChange = (event: any) => {
    if (event.nativeEvent.oldState === State.ACTIVE && zoomScale > 1) {
      // Pan ended - constrain to limits
      const maxPanDistance = ((zoomScale - 1) * 150) / 2;

      const newPanX = Math.max(
        -maxPanDistance,
        Math.min(maxPanDistance, event.nativeEvent.translationX),
      );
      const newPanY = Math.max(
        -maxPanDistance,
        Math.min(maxPanDistance, event.nativeEvent.translationY),
      );

      lastPanRef.current = { x: newPanX, y: newPanY };
    }
  };

  const closeZoomedImage = () => {
    setZoomedImageUri(null);
    setZoomScale(1);
    animatedScale.setValue(1);
    animatedPanX.setValue(0);
    animatedPanY.setValue(0);
    lastPanRef.current = { x: 0, y: 0 };
  };

  useEffect(() => {
    loadCards();
  }, [loadCards]);

  // Update pan when zoom scale changes
  useEffect(() => {
    if (zoomScale === 1) {
      animatedPanX.setValue(0);
      animatedPanY.setValue(0);
      lastPanRef.current = { x: 0, y: 0 };
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zoomScale]);

  const getGradeColor = (grade: number) => {
    if (grade <= 2) return "#ff6b6b";
    if (grade <= 4) return "#ffa94d";
    if (grade <= 6) return "#ffd43b";
    if (grade <= 8) return "#a9e34b";
    return "#51cf66";
  };

  const getGradeLabel = (grade: number) => {
    const labels: Record<number, string> = {
      1: "Poor",
      2: "Fair",
      3: "Good",
      4: "VG",
      5: "EX-MT",
      6: "EX",
      7: "NM",
      8: "NM-MT",
      9: "MT",
      10: "Gem MT",
    };
    return labels[grade] || "Unknown";
  };

  const handleDelete = (cardId: string) => {
    // show inline confirm modal
    setConfirmDeleteId(cardId);
  };

  const CardItem = ({ item }: { item: Card }) => (
    <View style={styles.cardItem}>
      {item.photoUri && (
        <TouchableOpacity
          onPress={() => setZoomedImageUri(item.photoUri || null)}
          activeOpacity={0.7}
        >
          <Image
            source={{ uri: item.photoUri }}
            style={[
              styles.cardImage,
              {
                width: responsive.imageWidth,
                height: responsive.imageHeight,
              },
            ]}
          />
        </TouchableOpacity>
      )}
      <View style={styles.cardInfo}>
        <Text
          style={[styles.cardName, { fontSize: responsive.cardNameFontSize }]}
          numberOfLines={1}
        >
          {item.cardName || "Unnamed Card"}
        </Text>
        <Text
          style={[styles.cardYear, { fontSize: responsive.cardInfoFontSize }]}
        >
          {item.year ? `Year: ${item.year}` : "Year: Unknown"}
        </Text>
        <Text
          style={[styles.cardDate, { fontSize: responsive.cardInfoFontSize }]}
        >
          {new Date(item.scannedDate).toLocaleDateString()}
        </Text>
      </View>
      <View
        style={[
          styles.gradeBox,
          { backgroundColor: getGradeColor(item.grade) },
        ]}
      >
        <Text style={styles.gradeNumber}>{item.grade}</Text>
        <Text style={styles.gradeLabel}>{getGradeLabel(item.grade)}</Text>
      </View>
      <View style={styles.actionButtons}>
        {item.aiAnalysis && (
          <TouchableOpacity
            style={styles.defectButton}
            onPress={() => setSelectedCardForDefects(item)}
          >
            <Text style={styles.defectButtonText}>👁️</Text>
          </TouchableOpacity>
        )}
        <TouchableOpacity
          style={[
            styles.deleteButton,
            {
              width: responsive.deleteButtonSize,
              height: responsive.deleteButtonSize,
            },
          ]}
          onPress={() => item.id && handleDelete(item.id)}
        >
          <Text style={styles.deleteText}>×</Text>
        </TouchableOpacity>
      </View>
    </View>
  );

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [notice, setNotice] = useState<{
    type: "error" | "success" | "info";
    message: string;
  } | null>(null);
  const [selectedCardForDefects, setSelectedCardForDefects] = useState<Card | null>(null);

  if (cards.length === 0) {
    return (
      <View style={styles.emptyContainer}>
        <Text style={styles.emptyText}>No cards scanned yet</Text>
        <Text style={styles.emptySubtext}>
          Tap the Scan tab to add your first card
        </Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      {notice && (
        <View style={{ padding: 12 }}>
          <InlineNotice
            type={notice.type}
            message={notice.message}
            onClose={() => setNotice(null)}
          />
        </View>
      )}
      <FlatList
        data={cards}
        renderItem={({ item }) => <CardItem item={item} />}
        keyExtractor={(item) => item.id || Math.random().toString()}
        refreshControl={
          <RefreshControl refreshing={loading} onRefresh={loadCards} />
        }
        contentContainerStyle={styles.listContent}
      />
      <ConfirmModal
        visible={!!confirmDeleteId}
        title="Delete Card"
        message="Are you sure you want to delete this card? This cannot be undone."
        onCancel={() => setConfirmDeleteId(null)}
        onConfirm={() => {
          if (confirmDeleteId) {
            removeCard(confirmDeleteId);
            setNotice({ type: "success", message: "Card deleted" });
          }
          setConfirmDeleteId(null);
        }}
      />

      <Modal
        visible={!!zoomedImageUri}
        transparent={true}
        animationType="fade"
        onRequestClose={() => closeZoomedImage()}
      >
        <View style={styles.modalContainer}>
          <Pressable
            style={styles.zoomOverlay}
            onPress={() => {
              if (zoomScale === 1) {
                closeZoomedImage();
              }
            }}
          >
            {zoomedImageUri && (
              <GestureHandlerRootView
                style={styles.gestureContainer}
                onLayout={(e) => {
                  const { x, y, width, height } = e.nativeEvent.layout;
                  containerDimensionsRef.current = { x, y, width, height };
                }}
              >
                <PinchGestureHandler
                  onGestureEvent={onPinchEvent}
                  onHandlerStateChange={onPinchHandlerStateChange}
                >
                  <Animated.View
                    style={[
                      styles.pinchContainer,
                      { transform: [{ scale: animatedScale }] },
                    ]}
                  >
                    <PanGestureHandler
                      onGestureEvent={onPanEvent}
                      onHandlerStateChange={onPanHandlerStateChange}
                      enabled={zoomScale > 1}
                    >
                      <Animated.View
                        style={[
                          styles.zoomedImageContainer,
                          {
                            transform: [
                              { translateX: animatedPanX },
                              { translateY: animatedPanY },
                            ],
                          },
                        ]}
                      >
                        <Animated.Image
                          source={{ uri: zoomedImageUri }}
                          style={styles.zoomedImage}
                          resizeMode="contain"
                        />
                      </Animated.View>
                    </PanGestureHandler>
                  </Animated.View>
                </PinchGestureHandler>
              </GestureHandlerRootView>
            )}
            <Text style={styles.zoomInstructions}>
              Pinch to zoom • Drag to pan
            </Text>
          </Pressable>
          <View style={styles.closeButtonOverlay}>
            <TouchableOpacity
              style={styles.closeButtonButton}
              onPress={closeZoomedImage}
              activeOpacity={0.7}
            >
              <Text style={styles.closeButtonText}>✕</Text>
            </TouchableOpacity>
          </View>
        </View>
      </Modal>

      {/* Defect Viewer Modal */}
      <Modal
        visible={!!selectedCardForDefects}
        transparent={false}
        animationType="slide"
        onRequestClose={() => setSelectedCardForDefects(null)}
      >
        {selectedCardForDefects && (
          <CardDefectViewer
            card={selectedCardForDefects}
            onClose={() => setSelectedCardForDefects(null)}
          />
        )}
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#0a0a0a",
  },
  listContent: {
    padding: 10,
  },
  cardItem: {
    backgroundColor: "#1a1a1a",
    borderRadius: 12,
    overflow: "hidden",
    marginBottom: 10,
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#333",
  },
  cardImage: {
    backgroundColor: "#2a2a2a",
  },
  cardInfo: {
    flex: 1,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  cardName: {
    color: "#fff",
    fontWeight: "600",
    marginBottom: 3,
  },
  cardYear: {
    color: "#999",
    marginBottom: 3,
  },
  cardDate: {
    color: "#666",
  },
  gradeBox: {
    minWidth: 60,
    minHeight: 80,
    justifyContent: "center",
    alignItems: "center",
    marginHorizontal: 6,
    paddingHorizontal: 4,
  },
  gradeNumber: {
    fontSize: 28,
    fontWeight: "bold",
    color: "#fff",
  },
  gradeLabel: {
    fontSize: 9,
    color: "#fff",
    fontWeight: "600",
    marginTop: 2,
  },
  actionButtons: {
    flexDirection: "row",
    gap: 0,
  },
  defectButton: {
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "#51cf66",
    minWidth: 44,
    minHeight: 80,
    paddingHorizontal: 8,
  },
  defectButtonText: {
    fontSize: 20,
  },
  deleteButton: {
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "#ff6b6b",
    minWidth: 44,
    minHeight: 80,
    paddingHorizontal: 8,
  },
  deleteText: {
    color: "#fff",
    fontSize: 28,
    fontWeight: "bold",
  },
  emptyContainer: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "#0a0a0a",
  },
  emptyText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "bold",
    marginBottom: 6,
  },
  emptySubtext: {
    color: "#999",
    fontSize: 12,
  },
  modalContainer: {
    flex: 1,
    position: "relative",
  },
  zoomOverlay: {
    flex: 1,
    backgroundColor: "rgba(0, 0, 0, 0.95)",
    justifyContent: "center",
    alignItems: "center",
    padding: 20,
  },
  gestureContainer: {
    flex: 1,
    width: "100%",
    height: "100%",
  },
  pinchContainer: {
    flex: 1,
    width: "100%",
    height: "100%",
  },
  zoomedImageContainer: {
    width: "100%",
    height: "100%",
  },
  zoomedImage: {
    width: "100%",
    height: "100%",
  },
  zoomInstructions: {
    position: "absolute",
    bottom: 30,
    alignSelf: "center",
    color: "#999",
    fontSize: 12,
    textAlign: "center",
  },
  closeButtonOverlay: {
    position: "absolute",
    top: 60,
    right: 20,
    width: 44,
    height: 44,
    zIndex: 1000,
  },
  closeButtonButton: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: "rgba(255, 107, 107, 0.9)",
    justifyContent: "center",
    alignItems: "center",
  },
  closeButtonText: {
    fontSize: 28,
    color: "#fff",
    fontWeight: "bold",
  },
});
