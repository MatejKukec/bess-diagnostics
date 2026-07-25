import type { CompositeNavigationProp } from "@react-navigation/native";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";

export type RootStackParamList = {
  Tabs: undefined;
  // methodShort is passed alongside the id so the header title renders
  // immediately instead of waiting for the live methods array to resolve it.
  MethodDetail: { methodId: string; methodShort?: string };
};

export type TabParamList = {
  Home: undefined;
  Details: undefined;
  Trends: undefined;
  AIAssistant: undefined;
};

export type RootStackNavigationProp = NativeStackNavigationProp<RootStackParamList>;

export type TabScreenNavigationProp<T extends keyof TabParamList> = CompositeNavigationProp<
  BottomTabNavigationProp<TabParamList, T>,
  RootStackNavigationProp
>;
