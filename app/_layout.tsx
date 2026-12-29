import { CardProvider } from "@/src/context/CardContext";
import { MaterialCommunityIcons } from "@expo/vector-icons";
import { Tabs } from "expo-router";
import { StatusBar } from "expo-status-bar";
import "react-native-reanimated";

export default function RootLayout() {
  return (
    <CardProvider>
      <Tabs
        screenOptions={{
          tabBarStyle: {
            backgroundColor: "#1a1a1a",
            borderTopColor: "#333",
            borderTopWidth: 1,
          },
          tabBarActiveTintColor: "#51cf66",
          tabBarInactiveTintColor: "#666",
          headerStyle: {
            backgroundColor: "#1a1a1a",
            borderBottomColor: "#333",
            borderBottomWidth: 1,
          },
          headerTintColor: "#fff",
          headerTitleStyle: {
            fontWeight: "bold",
          },
        }}
      >
        <Tabs.Screen
          name="scan"
          options={{
            title: "Scan",
            tabBarIcon: ({ color }) => (
              <MaterialCommunityIcons name="camera" size={24} color={color as string} />
            ),
            headerShown: false,
          }}
        />
        <Tabs.Screen
          name="collection"
          options={{
            title: "Collection",
            tabBarIcon: ({ color }) => (
              <MaterialCommunityIcons
                name="folder-multiple"
                size={24}
                color={color as string}
              />
            ),
          }}
        />
        <Tabs.Screen
          name="stats"
          options={{
            title: "Statistics",
            tabBarIcon: ({ color }) => (
              <MaterialCommunityIcons
                name="chart-box"
                size={24}
                color={color as string}
              />
            ),
          }}
        />
      </Tabs>
      <StatusBar style="light" />
    </CardProvider>
  );
}
