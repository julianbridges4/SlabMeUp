# SlabMeUp Development Guide

## Project Overview

SlabMeUp is a React Native mobile application built with Expo that allows users to:

- Scan trading and sports cards with their device camera
- Rate each card on a PSA-style 1-10 grading scale
- Maintain a collection of graded cards with photos
- View statistics about their collection

## Technology Stack

- **Language**: TypeScript
- **Framework**: React Native
- **Build Tool**: Expo
- **Navigation**: Expo Router (file-based routing)
- **State Management**: React Context API
- **Storage**: AsyncStorage (local persistence)
- **Icons**: Material Community Icons
- **Camera**: Expo Camera API

## Project Structure

### App Screens (`app/` directory)

- `_layout.tsx` - Main layout with bottom tab navigation
- `scan.tsx` - Card scanning and grading interface
- `collection.tsx` - Card collection list view
- `stats.tsx` - Collection statistics dashboard

### Components (`src/components/`)

- `GradeSelector.tsx` - Reusable grade selection UI (1-10 buttons)

### State Management (`src/context/`)

- `CardContext.tsx` - React Context for global card state
  - Provides card list management
  - Loading states
  - CRUD operations

### Utilities (`src/utils/`)

- `storage.ts` - AsyncStorage wrapper functions
  - `saveCard()` - Add new card
  - `getCards()` - Retrieve all cards
  - `updateCard()` - Modify existing card
  - `deleteCard()` - Remove card

## UI Design System

### Color Palette

- **Primary Background**: `#0a0a0a` (Black)
- **Secondary Background**: `#1a1a1a` (Dark Gray)
- **Border Color**: `#333` (Dark Gray)
- **Text Primary**: `#fff` (White)
- **Text Secondary**: `#999` (Gray)
- **Accent Color**: `#51cf66` (Green)
- **Error Color**: `#ff6b6b` (Red)

### Grade Color Mapping

```
1-2 (Poor/Fair)           → #ff6b6b (Red)
3-4 (Good/VG)             → #ffa94d (Orange)
5-6 (EX-MT/EX)            → #ffd43b (Yellow)
7-8 (NM/NM-MT)            → #a9e34b (Light Green)
9-10 (MT/Gem MT)          → #51cf66 (Dark Green)
```

### Typography

- **Headings**: Bold, 28-20px
- **Labels**: Bold, 14-16px
- **Body Text**: Regular, 12-14px
- **Small Text**: Regular, 10-11px

## Key Features Implementation

### 1. Camera Scanning (scan.tsx)

- Uses `CameraView` from `expo-camera`
- Displays frame guide overlay for proper card positioning
- `takePictureAsync()` captures photos
- Photos stored as URI in card object

### 2. Grade Selection (GradeSelector.tsx)

- 10 interactive buttons (grades 1-10)
- Color-coded based on grade
- Shows grade label (Poor, Fair, Good, etc.)
- Uses Pressable for accessibility

### 3. Collection Management (collection.tsx)

- FlatList for efficient rendering
- Pull-to-refresh using RefreshControl
- Horizontal card layout with:
  - Thumbnail image
  - Card info (name, year, date)
  - Grade display box
  - Delete button
- Delete confirmation alert

### 4. Statistics Dashboard (stats.tsx)

- Total card count
- Average grade calculation
- Grade distribution breakdown
- Horizontal bar chart visualization
- Color-coded bars matching grade colors

## Data Model

```typescript
interface Card {
  id?: string; // Generated from timestamp
  grade: number; // 1-10
  cardName?: string; // Optional user input
  year?: string; // Optional user input
  photoUri?: string; // File path to saved image
  scannedDate: string; // ISO timestamp
}
```

## Data Flow

1. **User scans card** → Camera capture
2. **Photo saved** → photoUri stored
3. **User selects grade** → Grade state updated
4. **Submit** → `addCard()` called
5. **Card saved** → AsyncStorage persistence
6. **CardContext updated** → UI re-renders
7. **Collection view reflects new card** → FlatList updates

## Navigation Structure

```
TabNavigator
├── Scan Screen
│   └── Tab: Camera icon
├── Collection Screen
│   └── Tab: Folder icon
└── Statistics Screen
    └── Tab: Chart icon
```

**Tab Navigation Features**:

- Bottom tabs for easy access
- Active tab color: `#51cf66` (green)
- Inactive tab color: `#666` (gray)
- Persistent across navigation
- Icon-based with Material Community Icons

## Storage & Persistence

### AsyncStorage Key

- Key: `@slabmeup_cards`
- Format: JSON array of Card objects
- Updated on every card operation
- Loads automatically on app start

### Storage Operations

```typescript
// Get all cards
const cards = await getCards();

// Save new card
const updatedCards = await saveCard(cardData);

// Update existing card
const updatedCards = await updateCard(cardId, newData);

// Delete card
const updatedCards = await deleteCard(cardId);
```

## Component Lifecycle

### App Initialization

1. `CardProvider` wraps app
2. Context provides card state
3. Each screen accesses context via `useContext(CardContext)`
4. On app launch, collection screen calls `loadCards()`

### Scanning Flow

1. User navigates to Scan tab
2. Camera permissions checked
3. CameraView renders with frame guide
4. Photo captured and URI stored in local state
5. Grade selector appears
6. On submit, card added to context and storage

### Collection Loading

1. `CollectionScreen` mounts
2. `useEffect` calls `loadCards()`
3. Loading state shows while fetching
4. FlatList renders cards when loaded
5. Pull-to-refresh available

## Common Tasks

### Adding a New Screen

1. Create `app/newscreen.tsx`
2. Add to `_layout.tsx` tabs
3. Use `CardContext` for shared state
4. Export as default component

### Modifying Grade System

1. Update `GradeSelector.tsx` labels
2. Change color mapping in `getGradeColor()`
3. Update display labels in `getGradeLabel()`
4. Update documentation

### Storing Additional Card Data

1. Extend `Card` interface in `CardContext.tsx`
2. Update storage functions in `storage.ts`
3. Add UI fields in scan screen
4. Update collection display if needed

## Performance Considerations

- **FlatList**: Optimized with `keyExtractor` for O(1) lookups
- **AsyncStorage**: Used for persistent local storage (simple, adequate)
- **Context**: Fine for this app size; consider Redux/Zustand if expanding
- **Image Storage**: Currently stores file URIs; consider compression for large collections

## Testing

### Manual Testing Checklist

- [ ] Scan and capture photo
- [ ] Select each grade (1-10)
- [ ] Submit card successfully
- [ ] View card in collection
- [ ] Verify grade colors
- [ ] Delete card with confirmation
- [ ] Check statistics update
- [ ] Pull to refresh collection
- [ ] Clear app data and relaunch
- [ ] Verify data persists across sessions

### Platform Testing

- [ ] Web (http://localhost:8081)
- [ ] Android (emulator or device)
- [ ] iOS (simulator or device)
- [ ] Expo Go app

## Deployment

### Build Web

```bash
npm run web
```

Serves at `http://localhost:8081`

### Build Android

```bash
npm run android
```

Requires Android Emulator or connected device

### Build iOS

```bash
npm run ios
```

Requires macOS and Xcode

### Production Build

```bash
# Requires Expo Account
eas build --platform android
eas build --platform ios
```

## Troubleshooting

### Metro Bundler Errors

- Clear cache: `npm run reset-project`
- Restart: `npm start`
- Remove node_modules: `rm -rf node_modules && npm install`

### Camera Permission Denied

- iOS: Settings > SlabMeUp > Camera
- Android: App Settings > Permissions > Camera

### Photos Not Saving

- Check device storage space
- Verify storage permissions
- Check AsyncStorage quota

### Context Not Updating

- Ensure `CardProvider` wraps components
- Use `useContext(CardContext)` in components
- Verify context exports in `CardContext.tsx`

## Future Enhancements

### Phase 2: Features

- [ ] Automatic card detection (ML Vision)
- [ ] Barcode/card number scanning
- [ ] Card lookup/price tracking
- [ ] Social features (share collection)
- [ ] Multi-user support

### Phase 3: Advanced

- [ ] Cloud backup (Firebase)
- [ ] Export collections (PDF/CSV)
- [ ] Wishlist/trading features
- [ ] Notifications for price changes
- [ ] PWA support for web

## Best Practices

### Code Style

- Use TypeScript for type safety
- Name components and functions clearly
- Extract reusable components
- Keep styles co-located with components

### State Management

- Use Context for simple shared state
- Keep local state in components when possible
- Avoid prop drilling (use Context for deeply nested props)

### Performance

- Use FlatList for long lists
- Memoize callbacks with useCallback
- Avoid creating new objects in render
- Lazy load images if collection grows large

## Resources

- [Expo Documentation](https://docs.expo.dev)
- [React Native Docs](https://reactnative.dev)
- [Expo Router](https://docs.expo.dev/router/introduction/)
- [AsyncStorage](https://react-native-async-storage.github.io/async-storage/)
- [PSA Grading Scale](https://www.psacard.com)

## Support & Contribution

For issues, improvements, or feature requests:

1. Create an issue describing the problem
2. Provide steps to reproduce
3. Include device/OS information
4. Attach error logs if applicable

---

**Last Updated**: January 2026
**Version**: 1.0.0
