import { CardContext } from "@/src/context/CardContext";
import React, { useContext } from "react";
import {
    ScrollView,
    StyleSheet,
    Text,
    View,
    useWindowDimensions,
} from "react-native";

export default function StatsScreen() {
  const { cards } = useContext(CardContext);
  const { width: windowWidth } = useWindowDimensions();

  // Create responsive styles based on window dimensions
  const getResponsiveStyles = () => {
    const isSmallScreen = windowWidth < 375;
    const padding = isSmallScreen ? 10 : 12;
    const barHeight = isSmallScreen ? 24 : 30;

    return {
      padding,
      barHeight,
      titleFontSize: Math.max(20, windowWidth / 18),
      sectionTitleFontSize: Math.max(14, windowWidth / 28),
      statValueFontSize: Math.max(20, windowWidth / 20),
      labelFontSize: Math.max(12, windowWidth / 35),
    };
  };

  const responsive = getResponsiveStyles();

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
        <Text style={[styles.title, { fontSize: responsive.titleFontSize }]}>
          Collection Stats
        </Text>
      </View>

      <View style={styles.statsGrid}>
        <View style={styles.statCard}>
          <Text
            style={[styles.statLabel, { fontSize: responsive.labelFontSize }]}
          >
            Total Cards
          </Text>
          <Text
            style={[
              styles.statValue,
              { fontSize: responsive.statValueFontSize },
            ]}
          >
            {stats.totalCards}
          </Text>
        </View>

        <View style={styles.statCard}>
          <Text
            style={[styles.statLabel, { fontSize: responsive.labelFontSize }]}
          >
            Average Grade
          </Text>
          <Text
            style={[
              styles.statValue,
              { fontSize: responsive.statValueFontSize },
            ]}
          >
            {stats.averageGrade}
          </Text>
        </View>
      </View>

      <View style={styles.section}>
        <Text
          style={[
            styles.sectionTitle,
            { fontSize: responsive.sectionTitleFontSize },
          ]}
        >
          Grade Distribution
        </Text>
        {[10, 9, 8, 7, 6, 5, 4, 3, 2, 1].map((grade) => {
          const count = stats.distribution[grade] || 0;
          const percentage =
            stats.totalCards > 0
              ? ((count / stats.totalCards) * 100).toFixed(0)
              : "0";

          return (
            <View
              key={grade}
              style={[styles.distributionRow, { height: responsive.barHeight }]}
            >
              <View
                style={[
                  styles.gradeIndicator,
                  { backgroundColor: getGradeColor(grade) },
                ]}
              >
                <Text
                  style={[
                    styles.gradeText,
                    { fontSize: responsive.labelFontSize },
                  ]}
                >
                  {grade}
                </Text>
              </View>
              <View style={styles.distributionLabel}>
                <Text
                  style={[
                    styles.gradeName,
                    { fontSize: responsive.labelFontSize },
                  ]}
                >
                  {getGradeLabel(grade)}
                </Text>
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
              <Text
                style={[
                  styles.countText,
                  { fontSize: responsive.labelFontSize },
                ]}
              >
                {count}
              </Text>
            </View>
          );
        })}
      </View>

      {stats.totalCards === 0 && (
        <View style={styles.emptyContainer}>
          <Text
            style={[
              styles.emptyText,
              { fontSize: responsive.sectionTitleFontSize + 4 },
            ]}
          >
            No cards to analyze yet
          </Text>
          <Text
            style={[
              styles.emptySubtext,
              { fontSize: responsive.labelFontSize },
            ]}
          >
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
    paddingHorizontal: 12,
    paddingVertical: 16,
    paddingTop: 32,
    backgroundColor: "#1a1a1a",
  },
  title: {
    color: "#fff",
    fontWeight: "bold",
  },
  statsGrid: {
    flexDirection: "row",
    paddingHorizontal: 10,
    paddingVertical: 16,
    gap: 10,
  },
  statCard: {
    flex: 1,
    backgroundColor: "#1a1a1a",
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 16,
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#333",
  },
  statLabel: {
    color: "#999",
    fontWeight: "600",
    marginBottom: 6,
  },
  statValue: {
    color: "#fff",
    fontWeight: "bold",
  },
  section: {
    paddingHorizontal: 12,
    paddingVertical: 16,
  },
  sectionTitle: {
    color: "#fff",
    fontWeight: "bold",
    marginBottom: 12,
  },
  distributionRow: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 10,
    gap: 6,
  },
  gradeIndicator: {
    width: 40,
    height: 40,
    borderRadius: 8,
    justifyContent: "center",
    alignItems: "center",
  },
  gradeText: {
    color: "#fff",
    fontWeight: "bold",
  },
  distributionLabel: {
    minWidth: 50,
  },
  gradeName: {
    color: "#999",
  },
  barContainer: {
    flex: 1,
    backgroundColor: "#2a2a2a",
    borderRadius: 4,
    overflow: "hidden",
  },
  bar: {
    height: "100%",
  },
  countText: {
    color: "#fff",
    fontWeight: "600",
    minWidth: 28,
    textAlign: "right",
  },
  emptyContainer: {
    justifyContent: "center",
    alignItems: "center",
    paddingVertical: 32,
  },
  emptyText: {
    color: "#fff",
    fontWeight: "bold",
    marginBottom: 6,
  },
  emptySubtext: {
    color: "#999",
  },
});
