import { CardContext } from "@/src/context/CardContext";
import React, { useContext } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";

export default function StatsScreen() {
  const { cards } = useContext(CardContext);

  interface Stats {
    totalCards: number;
    averageGrade: string;
    distribution: Record<number, number>;
  }

  const calculateStats = (): Stats => {
    if (cards.length === 0) {
      return {
        totalCards: 0,
        averageGrade: "0",
        distribution: {},
      };
    }

    const totalGrade = cards.reduce((sum, card) => sum + card.grade, 0);
    const averageGrade = (totalGrade / cards.length).toFixed(1);

    const distribution: Record<number, number> = {};
    cards.forEach((card) => {
      distribution[card.grade] = (distribution[card.grade] || 0) + 1;
    });

    return {
      totalCards: cards.length,
      averageGrade,
      distribution,
    };
  };

  const stats = calculateStats();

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

  return (
    <ScrollView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Collection Stats</Text>
      </View>

      <View style={styles.statsGrid}>
        <View style={styles.statCard}>
          <Text style={styles.statLabel}>Total Cards</Text>
          <Text style={styles.statValue}>{stats.totalCards}</Text>
        </View>

        <View style={styles.statCard}>
          <Text style={styles.statLabel}>Average Grade</Text>
          <Text style={styles.statValue}>{stats.averageGrade}</Text>
        </View>
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Grade Distribution</Text>
        {[10, 9, 8, 7, 6, 5, 4, 3, 2, 1].map((grade) => {
          const count = stats.distribution[grade] || 0;
          const percentage =
            stats.totalCards > 0
              ? ((count / stats.totalCards) * 100).toFixed(0)
              : "0";

          return (
            <View key={grade} style={styles.distributionRow}>
              <View
                style={[
                  styles.gradeIndicator,
                  { backgroundColor: getGradeColor(grade) },
                ]}
              >
                <Text style={styles.gradeText}>{grade}</Text>
              </View>
              <View style={styles.distributionLabel}>
                <Text style={styles.gradeName}>{getGradeLabel(grade)}</Text>
              </View>
              <View style={styles.barContainer}>
                <View
                  style={[
                    styles.bar,
                    {
                      width: `${percentage}%` as any,
                      backgroundColor: getGradeColor(grade),
                    },
                  ]}
                />
              </View>
              <Text style={styles.countText}>{count}</Text>
            </View>
          );
        })}
      </View>

      {stats.totalCards === 0 && (
        <View style={styles.emptyContainer}>
          <Text style={styles.emptyText}>No cards to analyze yet</Text>
          <Text style={styles.emptySubtext}>
            Start scanning cards to see statistics
          </Text>
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#0a0a0a",
  },
  header: {
    paddingHorizontal: 16,
    paddingVertical: 20,
    paddingTop: 40,
    backgroundColor: "#1a1a1a",
  },
  title: {
    color: "#fff",
    fontSize: 28,
    fontWeight: "bold",
  },
  statsGrid: {
    flexDirection: "row",
    paddingHorizontal: 16,
    paddingVertical: 20,
    gap: 12,
  },
  statCard: {
    flex: 1,
    backgroundColor: "#1a1a1a",
    borderRadius: 12,
    padding: 20,
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#333",
  },
  statLabel: {
    color: "#999",
    fontSize: 12,
    fontWeight: "600",
    marginBottom: 8,
  },
  statValue: {
    color: "#fff",
    fontSize: 32,
    fontWeight: "bold",
  },
  section: {
    paddingHorizontal: 16,
    paddingVertical: 20,
  },
  sectionTitle: {
    color: "#fff",
    fontSize: 18,
    fontWeight: "bold",
    marginBottom: 16,
  },
  distributionRow: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 12,
    gap: 8,
  },
  gradeIndicator: {
    width: 45,
    height: 45,
    borderRadius: 8,
    justifyContent: "center",
    alignItems: "center",
  },
  gradeText: {
    color: "#fff",
    fontSize: 18,
    fontWeight: "bold",
  },
  distributionLabel: {
    width: 60,
  },
  gradeName: {
    color: "#999",
    fontSize: 12,
  },
  barContainer: {
    flex: 1,
    height: 30,
    backgroundColor: "#2a2a2a",
    borderRadius: 4,
    overflow: "hidden",
  },
  bar: {
    height: "100%",
  },
  countText: {
    color: "#fff",
    fontSize: 14,
    fontWeight: "600",
    minWidth: 30,
    textAlign: "right",
  },
  emptyContainer: {
    justifyContent: "center",
    alignItems: "center",
    paddingVertical: 40,
  },
  emptyText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "bold",
    marginBottom: 8,
  },
  emptySubtext: {
    color: "#999",
    fontSize: 12,
  },
});
