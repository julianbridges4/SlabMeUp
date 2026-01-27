# SlabMeUp - Trading Card Grading App 🃏📊

A mobile application for scanning trading and sports cards and assigning PSA-style grades from 1-10.

## Features

### 📸 Card Scanning

- **Camera Integration**: Capture card photos using your device's camera
- **Card Frame Guide**: Visual framing guide to properly position cards in the camera view
- **High-Quality Images**: Store photos with each card for reference

### ⭐ PSA Grading System

Rate cards on a 1-10 scale with professional grading labels:

- **1**: Poor | **2**: Fair | **3**: Good | **4**: VG | **5**: EX-MT
- **6**: EX | **7**: NM | **8**: NM-MT | **9**: MT | **10**: Gem MT

### 📚 Collection Management

- **View All Cards**: Browse your entire card collection
- **Card Details**: See card name, year, grade, and scan date
- **Color-Coded Grades**: Visual indicators for each grade
- **Delete Cards**: Remove cards from your collection

### 📊 Collection Statistics

- **Total Cards Count**: Keep track of collection size
- **Average Grade**: Calculate average grade across collection
- **Grade Distribution**: Visual breakdown with histogram

## Quick Start

1. Install dependencies

   ```bash
   npm install
   ```

2. Start the development server

   ```bash
   npm run web          # Web
   npm run android      # Android
   npm run ios          # iOS
   npm start            # Expo Go
   ```

3. Open the app
   - **Web**: http://localhost:8081
   - **Mobile**: Scan QR code with Expo Go app

## Project Structure

```
SlabMeUp/
├── app/                          # Main app screens (Expo Router)
│   ├── _layout.tsx              # Navigation & layout with tabs
│   ├── scan.tsx                 # Card scanning screen
│   ├── collection.tsx           # Card collection view
│   └── stats.tsx                # Statistics dashboard
├── src/
│   ├── components/
│   │   └── GradeSelector.tsx    # Grade selection UI
│   ├── context/
│   │   └── CardContext.tsx      # Global card state
│   └── utils/
│       └── storage.ts           # Local storage utilities
├── package.json                  # Dependencies & scripts
└── README.md                      # This file
```

## Key Technologies

- **React Native** with Expo
- **TypeScript** for type safety
- **Expo Router** for file-based navigation
- **AsyncStorage** for persistent data
- **Expo Camera** for photo capture

## How to Use

### Scan a Card

1. Go to **Scan** tab
2. Grant camera permission
3. Position card in frame
4. Tap **Capture Card**
5. Select grade (1-10)
6. Tap **Submit Grade**

### View Collection

1. Go to **Collection** tab
2. See all scanned cards
3. Tap × to delete a card

### Check Statistics

1. Go to **Statistics** tab
2. View collection metrics
3. See grade distribution

## PSA Grading Scale

| Grade | Label          | Grade | Label          |
| ----- | -------------- | ----- | -------------- |
| 1     | Poor           | 6     | Excellent      |
| 2     | Fair           | 7     | Near Mint      |
| 3     | Good           | 8     | Near Mint-Mint |
| 4     | Very Good      | 9     | Mint           |
| 5     | Excellent-Mint | 10    | Gem Mint       |

## Color Coding

- 🔴 Red (1-2): Poor condition
- 🟠 Orange (3-4): Good condition
- 🟡 Yellow (5-6): Excellent condition
- 🟢 Light Green (7-8): Near Mint condition
- 🟢 Dark Green (9-10): Mint condition

## Development

```bash
# Clear cache and rebuild
npm run reset-project

# Install dependencies
npm install

# Run linter
npm run lint
```

## Features Roadmap

- ✅ Camera scanning
- ✅ PSA grading (1-10)
- ✅ Card collection storage
- ✅ Statistics dashboard
- 🔄 Planned: Auto card detection (ML)
- 🔄 Planned: Cloud backup
- 🔄 Planned: Price tracking

## License

Open source - available for personal use

---

**Grade your cards with confidence!** 📊✨

## Learn more

To learn more about developing your project with Expo, look at the following resources:

- [Expo documentation](https://docs.expo.dev/): Learn fundamentals, or go into advanced topics with our [guides](https://docs.expo.dev/guides).
- [Learn Expo tutorial](https://docs.expo.dev/tutorial/introduction/): Follow a step-by-step tutorial where you'll create a project that runs on Android, iOS, and the web.

## Join the community

Join our community of developers creating universal apps.

- [Expo on GitHub](https://github.com/expo/expo): View our open source platform and contribute.
- [Discord community](https://chat.expo.dev): Chat with Expo users and ask questions.
