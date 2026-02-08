import React from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";

type Props = {
  type: "error" | "success" | "info";
  message: string;
  onClose?: () => void;
};

export default function InlineNotice({ type, message, onClose }: Props) {
  const backgroundColor =
    type === "error" ? "#3b0d0d" : type === "success" ? "#093b12" : "#1a1a1a";
  const textColor =
    type === "error" ? "#ffd6d6" : type === "success" ? "#bff5c7" : "#fff";

  return (
    <View style={[styles.container, { backgroundColor }]}>
      <Text style={[styles.message, { color: textColor }]} numberOfLines={3}>
        {message}
      </Text>
      {onClose ? (
        <TouchableOpacity onPress={onClose} style={styles.close}>
          <Text style={[styles.closeText, { color: textColor }]}>✕</Text>
        </TouchableOpacity>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderRadius: 8,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: "rgba(255,255,255,0.06)",
  },
  message: {
    flex: 1,
    fontSize: 13,
    marginRight: 8,
  },
  close: {
    padding: 6,
  },
  closeText: {
    fontSize: 16,
    fontWeight: "700",
  },
});
