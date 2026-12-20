import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ThermometerSnowflake } from 'lucide-react';
import Button from '../common/Button';

export default function WeatherBanner({ weather }) {
  const navigate = useNavigate();

  return (
    <section className="cold-banner">
      <div className="flex items-center gap-3">
        <div
          style={{
            width: '40px',
            height: '40px',
            borderRadius: '10px',
            backgroundColor: 'var(--color-warning)',
            color: '#101B33',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0
          }}
        >
          <ThermometerSnowflake size={20} />
        </div>
        <div>
          <div className="font-bold text-sm">
            {weather.coldWaveStatus} · {weather.currentTemp}°C (Min {weather.minTemp}°C)
          </div>
          <div className="text-xs text-secondary">{weather.bannerMessage}</div>
        </div>
      </div>
      <Button variant="outline" size="sm" onClick={() => navigate('/weather')}>
        Open Weather Monitor
      </Button>
    </section>
  );
}
