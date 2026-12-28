import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { getGradeColor, getGradeLabel } from "../utils/grades";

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
