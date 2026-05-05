import React from "react";
const NotFoundPage: React.FC = () => (
  <div style={{padding:"2rem",textAlign:"center"}}>
    <h1>404 — Not Found</h1>
    <p>The page you're looking for doesn't exist.</p>
    <a href="/dashboard">← Back to Dashboard</a>
  </div>
);
export default NotFoundPage;
