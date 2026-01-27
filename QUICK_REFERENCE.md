# SlabMeUp - Quick Reference Guide

## 🚀 Quick Start

### Web Version (Currently Running)

```
Open: http://localhost:8081
```

### Stop & Start Server

```bash
# Stop current server (Ctrl+C in terminal)
Ctrl+C

# Start again
npm run web
```

---

## 📱 App Screens

### Tab 1: Scan 📸

1. Allow camera permission
2. Position card in white frame
3. Tap "📸 Capture Card"
4. Select grade (1-10 buttons)
5. (Optional) Add card name & year
6. Tap "Submit Grade"

### Tab 2: Collection 📚

- See all your scanned cards
- Pull down to refresh
- Tap × to delete card
- Shows: Image, name, year, date, grade

### Tab 3: Stats 📊

- Total cards count
- Average grade
- Grade breakdown chart
- Visual distribution

---

## 🎨 Grade Colors

| Grade | Color          | Meaning   |
| ----- | -------------- | --------- |
| 1-2   | 🔴 Red         | Poor/Fair |
| 3-4   | 🟠 Orange      | Good      |
| 5-6   | 🟡 Yellow      | Excellent |
| 7-8   | 🟢 Light Green | Near Mint |
| 9-10  | 🟢 Dark Green  | Mint      |

---

## 💻 Command Reference

```bash
# Web
npm run web

# Android
npm run android

# iOS
npm run ios

# Expo Go
npm start

# Lint
npm run lint

# Reset project
npm run reset-project
```

---

## 📂 Key Files

| File                               | Purpose            |
| ---------------------------------- | ------------------ |
| `app/_layout.tsx`                  | Navigation & tabs  |
| `app/scan.tsx`                     | Scanning interface |
| `app/collection.tsx`               | Card list          |
| `app/stats.tsx`                    | Statistics         |
| `src/context/CardContext.tsx`      | State management   |
| `src/utils/storage.ts`             | Local storage      |
| `src/components/GradeSelector.tsx` | Grade buttons      |

---

## 🔧 Troubleshooting

### App won't start

```bash
npm run reset-project
npm install
npm run web
```

### Permission issues

- iOS: Settings > SlabMeUp > Camera
- Android: Grant permission when asked

### Photos not saving

- Check device storage
- Check camera permissions
- Restart app

---

## 🎯 PSA Grades

1. Poor | 2. Fair | 3. Good | 4. VG | 5. EX-MT
2. EX | 7. NM | 8. NM-MT | 9. MT | 10. Gem MT

---

## 📚 Full Docs

- **User Guide**: README.md
- **Dev Guide**: .github/copilot-instructions.md
- **Project Details**: PROJECT_OVERVIEW.md
- **Build Info**: BUILD_SUMMARY.md

---

## ✨ Features

✅ Camera scanning  
✅ PSA grading (1-10)  
✅ Card collection  
✅ Statistics  
✅ Local storage  
✅ Dark theme  
✅ Tab navigation

---

**Status**: ✅ Running at http://localhost:8081
