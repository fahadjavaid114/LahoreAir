import React from 'react';
import { getAQIInfo } from '../api';

const AQIBadge = ({ aqi }) => {
  const { category, color, textColor, bgColor, icon } = getAQIInfo(aqi);

  return (
    <div
      className="aqi-badge flex items-center shadow-sm"
      style={{
        backgroundColor: bgColor,
        color: color,
        border: `1px solid ${color}40`,
      }}
    >
      <span className="relative flex h-2 w-2 mr-1">
        <span
          className="animate-ping absolute inline-flex h-full w-full rounded-full opacity-75"
          style={{ backgroundColor: color }}
        ></span>
        <span
          className="relative inline-flex rounded-full h-2 w-2"
          style={{ backgroundColor: color }}
        ></span>
      </span>
      <span className="mr-1">{icon}</span>
      <span>{category}</span>
    </div>
  );
};

export default AQIBadge;
