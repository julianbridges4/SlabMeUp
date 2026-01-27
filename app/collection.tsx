import { CardContext } from "@/src/context/CardContext";
import React, { useContext, useEffect } from "react";
import {
    Alert,
    FlatList,
    Image,
    RefreshControl,
    StyleSheet,
    Text,
    TouchableOpacity,
    View,
} from "react-native";

export default function CollectionScreen() {
  const { cards, loadCards, removeCard, loading } = useContext(CardContext);

  useEffect(() => {
    loadCards();
  }, [loadCards]);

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
    Alert.alert("Delete Card", "Are you sure?", [
      { text: "Cancel" },
      {
        text: "Delete",
        onPress: () => removeCard(cardId),
        style: "destructive",
      },
    ]);
  };

  interface Card {
    id?: string;
    photoUri?: string;
    cardName?: string;
    year?: string;
    scannedDate: string;
    grade: number;
  }

  const CardItem = ({ item }: { item: Card }) => (
    <View style={styles.cardItem}>
      {item.photoUri && (
        <Image source={{ uri: item.photoUri }} style={styles.cardImage} />
      )}
      <View style={styles.cardInfo}>
        <Text style={styles.cardName}>{item.cardName || "Unnamed Card"}</Text>
        <Text style={styles.cardYear}>
          {item.year ? `Year: ${item.year}` : "Year: Unknown"}
        </Text>
        <Text style={styles.cardDate}>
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
      <TouchableOpacity
        style={styles.deleteButton}
        onPress={() => item.id && handleDelete(item.id)}
      >
        <Text style={styles.deleteText}>×</Text>
      </TouchableOpacity>
    </View>
  );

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
      <FlatList
        data={cards}
        renderItem={({ item }) => <CardItem item={item} />}
        keyExtractor={(item) => item.id || Math.random().toString()}
        refreshControl={
          <RefreshControl refreshing={loading} onRefresh={loadCards} />
        }
        contentContainerStyle={styles.listContent}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#0a0a0a",
  },
  listContent: {
    padding: 12,
  },
  cardItem: {
    backgroundColor: "#1a1a1a",
    borderRadius: 12,
    overflow: "hidden",
    marginBottom: 12,
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#333",
  },
  cardImage: {
    width: 80,
    height: 120,
    backgroundColor: "#2a2a2a",
  },
  cardInfo: {
    flex: 1,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  cardName: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "600",
    marginBottom: 4,
  },
  cardYear: {
    color: "#999",
    fontSize: 12,
    marginBottom: 4,
  },
  cardDate: {
    color: "#666",
    fontSize: 11,
  },
  gradeBox: {
    width: 70,
    height: 100,
    justifyContent: "center",
    alignItems: "center",
    marginHorizontal: 8,
  },
  gradeNumber: {
    fontSize: 32,
    fontWeight: "bold",
    color: "#fff",
  },
  gradeLabel: {
    fontSize: 10,
    color: "#fff",
    fontWeight: "600",
    marginTop: 2,
  },
  deleteButton: {
    width: 40,
    height: 100,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "#ff6b6b",
  },
  deleteText: {
    color: "#fff",
    fontSize: 32,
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
    fontSize: 18,
    fontWeight: "bold",
    marginBottom: 8,
  },
  emptySubtext: {
    color: "#999",
    fontSize: 14,
  },
});
