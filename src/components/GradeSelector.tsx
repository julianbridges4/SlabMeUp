import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

interface GradeSelectorProps {
  grade: number | null;
  onGradeChange: (grade: number) => void;
}

export const GradeSelector: React.FC<GradeSelectorProps> = ({
  grade,
  onGradeChange,
}) => {
  return (
    <View style={styles.container}>
      {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((num) => (
        <GradeButton
          key={num}
          grade={num}
          selected={grade === num}
          onPress={() => onGradeChange(num)}
        />
      ))}
    </View>
  );
};

interface GradeButtonProps {
  grade: number;
  selected: boolean;
  onPress: () => void;
}

const GradeButton: React.FC<GradeButtonProps> = ({
  grade,
  selected,
  onPress,
}) => {
  const getGradeLabel = (g: number) => {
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
    return labels[g];
  };

  return (
    <Pressable
      onPress={onPress}
      style={[
        styles.button,
        selected && styles.buttonSelected,
        { backgroundColor: getGradeColor(grade) },
      ]}
    >
      <Text style={[styles.buttonText, selected && styles.buttonTextSelected]}>
        {grade}
      </Text>
      <Text style={styles.labelText}>{getGradeLabel(grade)}</Text>
    </Pressable>
  );
};

const getGradeColor = (grade: number) => {
  if (grade <= 2) return "#ff6b6b";
  if (grade <= 4) return "#ffa94d";
  if (grade <= 6) return "#ffd43b";
  if (grade <= 8) return "#a9e34b";
  return "#51cf66";
};

const styles = StyleSheet.create({
  container: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-around",
    paddingHorizontal: 10,
    gap: 10,
  },
  button: {
    width: "30%",
    aspectRatio: 1,
    justifyContent: "center",
    alignItems: "center",
    borderRadius: 12,
    marginBottom: 10,
    borderWidth: 2,
    borderColor: "transparent",
  },
  buttonSelected: {
    borderColor: "#000",
    borderWidth: 3,
  },
  buttonText: {
    fontSize: 24,
    fontWeight: "bold",
    color: "#fff",
  },
  buttonTextSelected: {
    fontSize: 28,
  },
  labelText: {
    fontSize: 10,
    color: "#fff",
    marginTop: 4,
    fontWeight: "600",
  },
});
