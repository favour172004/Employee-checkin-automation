import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import Approvals from "./pages/Approvals";
import Checkins from "./pages/Checkins";
import Overview from "./pages/Overview";
import Timesheets from "./pages/Timesheets";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Overview />} />
          <Route path="check-ins" element={<Checkins />} />
          <Route path="timesheets" element={<Timesheets />} />
          <Route path="approvals" element={<Approvals />} />
          <Route path="*" element={<Overview />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
