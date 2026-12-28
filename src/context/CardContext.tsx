import React, { createContext, ReactNode, useCallback, useState } from "react";
import { deleteCard, getCards, saveCard, updateCard } from "../utils/storage";

export interface DefectCoord {
  x: number;
  y: number;
  severity: number;  // 0-1 scale
  length?: number;   // For scratches
  width?: number;    // For creases
}

export interface CenteringData {
  left: number;
  right: number;
  top: number;
  bottom: number;
  score: number;  // 0-1 scale (overall)
  h_centering?: number;  // 0-1 scale (horizontal balance)
  v_centering?: number;  // 0-1 scale (vertical balance)
}

export interface EdgeCornerData {
  edge_score: number;  // 0-1 scale
  corner_score: number;  // 0-1 scale
}

export interface AIAnalysisData {
  surfaceDefects: {
    scratches: DefectCoord[];
    creases: DefectCoord[];
    conditionScore: number;  // 0-1 scale
    damagePercentage: number;  // 0-100
  };
  centering: CenteringData;
  edgeCorner: EdgeCornerData;
  imageQuality: {
    contrast: number;
    brightness: number;
    sharpness: number;
    noise_level: number;
    quality_score: number;
  };
}

interface Card {
  id?: string;
  grade: number;
  cardName?: string;
  year?: string;
  photoUri?: string;
  scannedDate: string;
  aiAnalysis?: AIAnalysisData;  // Optional AI analysis data
}

export type { Card };

interface CardContextType {
  cards: Card[];
  loading: boolean;
  loadCards: () => Promise<void>;
  addCard: (cardData: Omit<Card, "id">) => Promise<Card>;
  removeCard: (cardId: string) => Promise<void>;
  editCard: (cardId: string, updatedData: Partial<Card>) => Promise<void>;
}

export const CardContext = createContext<CardContextType>({
  cards: [],
  loading: false,
  loadCards: async () => {},
  addCard: async () => ({ grade: 0, scannedDate: "" }),
  removeCard: async () => {},
  editCard: async () => {},
});

interface CardProviderProps {
  children: ReactNode;
}

export const CardProvider: React.FC<CardProviderProps> = ({ children }) => {
  const [cards, setCards] = useState<Card[]>([]);
  const [loading, setLoading] = useState(false);

  const loadCards = useCallback(async () => {
    setLoading(true);
    try {
      const loadedCards = await getCards();
      setCards(loadedCards);
    } catch (error) {
      console.error("Error loading cards:", error);
    } finally {
      setLoading(false);
    }
  }, []);

  const addCard = useCallback(
    async (cardData: Omit<Card, "id">): Promise<Card> => {
      try {
        const updatedCards = await saveCard(cardData);
        setCards(updatedCards);
        return updatedCards[updatedCards.length - 1];
      } catch (error) {
        console.error("Error adding card:", error);
        throw error;
      }
    },
    [],
  );

  const removeCard = useCallback(async (cardId: string) => {
    try {
      const updatedCards = await deleteCard(cardId);
      setCards(updatedCards);
    } catch (error) {
      console.error("Error removing card:", error);
      throw error;
    }
  }, []);

  const editCard = useCallback(
    async (cardId: string, updatedData: Partial<Card>) => {
      try {
        const updatedCards = await updateCard(cardId, updatedData);
        setCards(updatedCards);
      } catch (error) {
        console.error("Error editing card:", error);
        throw error;
      }
    },
    [],
  );

  return (
    <CardContext.Provider
      value={{ cards, loading, loadCards, addCard, removeCard, editCard }}
    >
      {children}
    </CardContext.Provider>
  );
};
