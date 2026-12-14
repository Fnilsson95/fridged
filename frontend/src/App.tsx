import { Route, Routes } from "react-router-dom";

import BottomNav from "@/components/BottomNav";
import DashboardPage from "@/features/dashboard/DashboardPage";
import HistoryPage from "@/features/history/HistoryPage";
import InventoryPage from "@/features/inventory/InventoryPage";
import ProductPage from "@/features/products/ProductPage";
import UnknownPage from "@/features/unknown/UnknownPage";

export default function App() {
  return (
    <>
      <main className="mx-auto max-w-md p-4 pb-24">
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/inventory" element={<InventoryPage />} />
          <Route path="/unknown" element={<UnknownPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/products/:id" element={<ProductPage />} />
        </Routes>
      </main>
      <BottomNav />
    </>
  );
}
