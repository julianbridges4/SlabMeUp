import AsyncStorage from "@react-native-async-storage/async-storage";

import type { Card } from "../types/card";
import { withCurrentImagePaths } from "./cardImages";

const CARDS_KEY = "@slabmeup_cards";

export const saveCard = async (card: Omit<Card, "id">): Promise<Card[]> => {
  try {
    const existingCards = await getCards();
    const newCard: Card = { ...card, id: Date.now().toString() };
    const updatedCards = [...existingCards, newCard];
    await AsyncStorage.setItem(CARDS_KEY, JSON.stringify(updatedCards));
    return updatedCards;
  } catch (error) {
    console.error("Error saving card:", error);
    throw error;
  }
};

export const getCards = async (): Promise<Card[]> => {
  try {
    const cards = await AsyncStorage.getItem(CARDS_KEY);
    return cards ? (JSON.parse(cards) as Card[]).map(withCurrentImagePaths) : [];
  } catch (error) {
    console.error("Error retrieving cards:", error);
    return [];
  }
};

export const deleteCard = async (cardId: string): Promise<Card[]> => {
  try {
    const cards = await getCards();
    const updatedCards = cards.filter((card) => card.id !== cardId);
    await AsyncStorage.setItem(CARDS_KEY, JSON.stringify(updatedCards));
    return updatedCards;
  } catch (error) {
    console.error("Error deleting card:", error);
    throw error;
  }
};

export const updateCard = async (
  cardId: string,
  updatedData: Partial<Card>,
): Promise<Card[]> => {
  try {
    const cards = await getCards();
    const updatedCards = cards.map((card) =>
      card.id === cardId ? { ...card, ...updatedData } : card,
    );
    await AsyncStorage.setItem(CARDS_KEY, JSON.stringify(updatedCards));
    return updatedCards;
  } catch (error) {
    console.error("Error updating card:", error);
    throw error;
  }
};
