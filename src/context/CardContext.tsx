import React, { createContext, ReactNode, useCallback, useState } from "react";
import { deleteCardImages } from "../utils/cardImages";
import { deleteCard, getCards, saveCard, updateCard } from "../utils/storage";

import type { Card } from "../types/card";

export type {
  AIAnalysisData,
  Card,
  CenteringData,
  DefectCoord,
  EdgeCornerData,
} from "../types/card";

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
      const removed = (await getCards()).find((card) => card.id === cardId);
      const updatedCards = await deleteCard(cardId);
      setCards(updatedCards);
      if (removed) await deleteCardImages(removed);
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
