interface TradeoffSliderProps {
  value: number;
  onChange: (value: number) => void;
}

export function TradeoffSlider({ value, onChange }: TradeoffSliderProps) {
  return (
    <div className="tradeoff-slider">
      <div className="tradeoff-slider-head">
        <span>Speed-first</span>
        <strong>{value < 50 ? "Faster delivery" : value > 50 ? "Lower cost" : "Balanced"}</strong>
        <span>Cost-first</span>
      </div>
      <input
        type="range"
        min="0"
        max="100"
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
      <p>
        Slide left to prioritize transit time. Slide right to prioritize cost. Risk remains a protected share of the
        final score.
      </p>
    </div>
  );
}
