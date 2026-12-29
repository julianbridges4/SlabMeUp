import React from "react";
import { StyleSheet, type StyleProp, type ViewStyle } from "react-native";
import {
  GestureDetector,
  usePanGesture,
  usePinchGesture,
  useSimultaneousGestures,
} from "react-native-gesture-handler";
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withTiming,
} from "react-native-reanimated";
import { scheduleOnRN } from "react-native-worklets";

const MIN_SCALE = 1;
const MAX_SCALE = 4;

type Props = {
  uri: string;
  style?: StyleProp<ViewStyle>;
  /** Called with true when the image becomes zoomed in, false when back at 1x. */
  onZoomedChange?: (zoomed: boolean) => void;
};

function clamp(value: number, min: number, max: number) {
  "worklet";
  return Math.min(max, Math.max(min, value));
}

/**
 * Pinch to zoom (1x to 4x) and drag to pan an image. Zoom and position carry
 * over between gestures, and panning stops at the image's edges.
 */
export default function ZoomableImage({ uri, style, onZoomedChange }: Props) {
  const scale = useSharedValue(1);
  const translateX = useSharedValue(0);
  const translateY = useSharedValue(0);
  const width = useSharedValue(0);
  const height = useSharedValue(0);
  const start = useSharedValue({ scale: 1, x: 0, y: 0 });
  const zoomed = useSharedValue(false);

  // Scaling about the center by s lets the image move (s - 1) / 2 of its size each way
  const clampPan = () => {
    "worklet";
    const maxX = ((scale.value - 1) * width.value) / 2;
    const maxY = ((scale.value - 1) * height.value) / 2;
    translateX.value = clamp(translateX.value, -maxX, maxX);
    translateY.value = clamp(translateY.value, -maxY, maxY);
  };

  const reportZoom = (targetScale: number) => {
    "worklet";
    const now = targetScale > MIN_SCALE;
    if (now !== zoomed.value) {
      zoomed.value = now;
      if (onZoomedChange) {
        scheduleOnRN(onZoomedChange, now);
      }
    }
  };

  const pinch = usePinchGesture({
    onActivate: () => {
      "worklet";
      start.value = { ...start.value, scale: scale.value };
    },
    onUpdate: (event) => {
      "worklet";
      scale.value = clamp(start.value.scale * event.scale, MIN_SCALE, MAX_SCALE);
      clampPan();
    },
    onDeactivate: () => {
      "worklet";
      // Released at (nearly) 1x: settle back to unzoomed and centered
      if (scale.value < MIN_SCALE + 0.05) {
        scale.value = withTiming(MIN_SCALE);
        translateX.value = withTiming(0);
        translateY.value = withTiming(0);
        reportZoom(MIN_SCALE);
      } else {
        reportZoom(scale.value);
      }
    },
  });

  const pan = usePanGesture({
    onActivate: () => {
      "worklet";
      start.value = { ...start.value, x: translateX.value, y: translateY.value };
    },
    onUpdate: (event) => {
      "worklet";
      translateX.value = start.value.x + event.translationX;
      translateY.value = start.value.y + event.translationY;
      clampPan();
    },
  });

  const gesture = useSimultaneousGestures(pinch, pan);

  const animatedStyle = useAnimatedStyle(() => ({
    transform: [
      { translateX: translateX.value },
      { translateY: translateY.value },
      { scale: scale.value },
    ],
  }));

  return (
    <GestureDetector gesture={gesture}>
      <Animated.View
        style={[styles.container, style]}
        onLayout={(e) => {
          width.value = e.nativeEvent.layout.width;
          height.value = e.nativeEvent.layout.height;
        }}
      >
        <Animated.Image
          source={{ uri }}
          style={[styles.image, animatedStyle]}
          resizeMode="contain"
        />
      </Animated.View>
    </GestureDetector>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    width: "100%",
    overflow: "hidden",
  },
  image: {
    width: "100%",
    height: "100%",
  },
});
