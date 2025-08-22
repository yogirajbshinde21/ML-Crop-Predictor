import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';

const API_BASE_URL = 'http://127.0.0.1:5000';

const CropComparison = () => {
  const { t } = useTranslation();
  const [dropdownData, setDropdownData] = useState({});
  const [selectedRegion, setSelectedRegion] = useState('');
  const [selectedSoilType, setSelectedSoilType] = useState('');
  const [selectedCrops, setSelectedCrops] = useState([]);
  const [loading, setLoading] = useState(false);
  const [comparisonResults, setComparisonResults] = useState(null);
  const [error, setError] = useState('');
  const [availableCrops, setAvailableCrops] = useState([]);

  // Fetch dropdown data on component mount
  useEffect(() => {
    const fetchDropdownData = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/dropdown-data`);
        const data = await response.json();
        setDropdownData(data);
        setAvailableCrops(data['Crop Name'] || []);
      } catch (error) {
        console.error('Error fetching dropdown data:', error);
        setError(t('errors.dropdownFailed'));
      }
    };

    fetchDropdownData();
  }, []);

  const handleCropSelection = (crop) => {
    if (selectedCrops.includes(crop)) {
      setSelectedCrops(selectedCrops.filter(c => c !== crop));
    } else if (selectedCrops.length < 3) {
      setSelectedCrops([...selectedCrops, crop]);
    }
  };

  const handleCompare = async () => {
    if (!selectedRegion || !selectedSoilType || selectedCrops.length < 2) {
      setError(t('comparison.form.selectRequirements'));
      return;
    }

    setLoading(true);
    setError('');

    try {
      const response = await fetch(`${API_BASE_URL}/compare-crops`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          Region: selectedRegion,
          'Soil Type': selectedSoilType,
          crops: selectedCrops,
        }),
      });

      const data = await response.json();

      if (response.ok) {
        setComparisonResults(data);
      } else {
        setError(data.error || t('errors.fetchFailed'));
      }
    } catch (error) {
      console.error('Error during comparison:', error);
      setError(t('errors.fetchFailed'));
    } finally {
      setLoading(false);
    }
  };

  const getRiskColor = (risk) => {
    if (risk <= 30) return '#22c55e'; // Green
    if (risk <= 60) return '#f59e0b'; // Yellow
    return '#ef4444'; // Red
  };

  const getScoreColor = (score) => {
    if (score >= 70) return '#22c55e'; // Green
    if (score >= 50) return '#f59e0b'; // Yellow
    return '#ef4444'; // Red
  };

  const RadarChart = ({ data, cropName }) => {
    const metrics = [
      { key: 'resource_efficiency_score', label: t('comparison.performance.resourceEfficiency') },
      { key: 'economic_viability_score', label: t('comparison.performance.economicViability') },
      { key: 'sustainability_index', label: t('comparison.performance.sustainability') },
      { key: 'inverted_risk', label: t('comparison.performance.riskManagement') } // Inverted risk for better visualization
    ];

    // Create SVG radar chart
    const size = 200;
    const center = size / 2;
    const radius = 70;
    const angleStep = (2 * Math.PI) / metrics.length;

    const getPoint = (value, index) => {
      const angle = index * angleStep - Math.PI / 2;
      const distance = (value / 100) * radius;
      return {
        x: center + distance * Math.cos(angle),
        y: center + distance * Math.sin(angle)
      };
    };

    const points = metrics.map((metric, index) => {
      let value = data[metric.key];
      if (metric.key === 'inverted_risk') {
        value = 100 - data.risk_assessment.overall_risk; // Invert risk for visualization
      }
      return getPoint(value, index);
    });

    const pathData = points.map((point, index) => 
      `${index === 0 ? 'M' : 'L'} ${point.x} ${point.y}`
    ).join(' ') + ' Z';

    return (
      <div className="radar-chart-container">
        <h4 className="radar-chart-title">{cropName} Performance</h4>
        <svg width={size} height={size} className="radar-chart">
          {/* Grid circles */}
          {[20, 40, 60, 80, 100].map(percent => (
            <circle
              key={percent}
              cx={center}
              cy={center}
              r={(percent / 100) * radius}
              fill="none"
              stroke="#e5e7eb"
              strokeWidth="1"
            />
          ))}
          
          {/* Grid lines */}
          {metrics.map((_, index) => {
            const angle = index * angleStep - Math.PI / 2;
            const endX = center + radius * Math.cos(angle);
            const endY = center + radius * Math.sin(angle);
            return (
              <line
                key={index}
                x1={center}
                y1={center}
                x2={endX}
                y2={endY}
                stroke="#e5e7eb"
                strokeWidth="1"
              />
            );
          })}
          
          {/* Data area */}
          <path
            d={pathData}
            fill="rgba(34, 197, 94, 0.2)"
            stroke="#22c55e"
            strokeWidth="2"
          />
          
          {/* Data points */}
          {points.map((point, index) => (
            <circle
              key={index}
              cx={point.x}
              cy={point.y}
              r="4"
              fill="#22c55e"
            />
          ))}
          
          {/* Labels */}
          {metrics.map((metric, index) => {
            const angle = index * angleStep - Math.PI / 2;
            const labelX = center + (radius + 20) * Math.cos(angle);
            const labelY = center + (radius + 20) * Math.sin(angle);
            return (
              <text
                key={index}
                x={labelX}
                y={labelY}
                textAnchor="middle"
                fontSize="10"
                fill="#374151"
                className="radar-label"
              >
                {metric.label}
              </text>
            );
          })}
        </svg>
      </div>
    );
  };

  return (
    <div className="crop-comparison-container">
      <div className="comparison-header">
        <h2>{t('comparison.title')}</h2>
        <p>{t('comparison.subtitle')}</p>
      </div>

      {/* Input Section */}
      <div className="comparison-inputs">
        <div className="input-grid">
          <div className="input-group">
            <label>{t('comparison.form.region')}</label>
            <select 
              value={selectedRegion} 
              onChange={(e) => setSelectedRegion(e.target.value)}
              className="select-input"
            >
              <option value="">{t('comparison.form.selectRegion')}</option>
              {(dropdownData.Region || []).map((region) => (
                <option key={region} value={region}>{t(`regions.${region}`, { defaultValue: region })}</option>
              ))}
            </select>
          </div>

          <div className="input-group">
            <label>{t('comparison.form.soilType')}</label>
            <select 
              value={selectedSoilType} 
              onChange={(e) => setSelectedSoilType(e.target.value)}
              className="select-input"
            >
              <option value="">{t('comparison.form.selectSoilType')}</option>
              {(dropdownData['Soil Type'] || []).map((soil) => (
                <option key={soil} value={soil}>{t(`soilTypes.${soil}`, { defaultValue: soil })}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Crop Selection */}
        <div className="crop-selection-section">
          <label>{t('comparison.form.selectCrops')}</label>
          <div className="crop-chips">
            {availableCrops.map((crop) => (
              <button
                key={crop}
                className={`crop-chip ${selectedCrops.includes(crop) ? 'selected' : ''}`}
                onClick={() => handleCropSelection(crop)}
                disabled={!selectedCrops.includes(crop) && selectedCrops.length >= 3}
              >
                {crop}
                {selectedCrops.includes(crop) && <span className="chip-close">×</span>}
              </button>
            ))}
          </div>
          <div className="selection-info">
            {t('comparison.form.selectedInfo', { count: selectedCrops.length })}
          </div>
        </div>

        <button 
          onClick={handleCompare}
          disabled={loading || !selectedRegion || !selectedSoilType || selectedCrops.length < 2}
          className="compare-button"
        >
          {loading ? t('comparison.form.analyzing') : t('comparison.form.compareButton')}
        </button>
      </div>

      {error && (
        <div className="error-message">
          ⚠️ {error}
        </div>
      )}

      {/* Results Section */}
      {comparisonResults && (
        <div className="comparison-results">
          {/* Best Choice Highlight */}
          <div className="best-choice-card">
            <h3>{t('comparison.results.bestChoice')}</h3>
            <div className="best-choice-content">
              <div className="best-crop-name">{comparisonResults.best_choice_analysis.recommended_crop}</div>
              <div className="best-crop-score">
                {t('comparison.results.overallScore')} {parseFloat(comparisonResults.best_choice_analysis.overall_score).toFixed(1)}/100
              </div>
              <div className="best-crop-reason">{comparisonResults.best_choice_analysis.reasoning}</div>
            </div>
          </div>

          {/* Comparative Insights */}
          <div className="insights-section">
            <h3>{t('comparison.results.insights')}</h3>
            <div className="insights-grid">
              {comparisonResults.comparative_insights.map((insight, index) => (
                <div key={index} className="insight-item">
                  {insight}
                </div>
              ))}
            </div>
          </div>

          {/* Radar Charts */}
          <div className="radar-charts-section">
            <h3>{t('comparison.results.performanceAnalysis')}</h3>
            <div className="radar-charts-grid">
              {comparisonResults.comparison_results.map((result, index) => (
                <RadarChart key={index} data={result} cropName={result.crop_name} />
              ))}
            </div>
          </div>

          {/* Detailed Comparison Cards */}
          <div className="detailed-comparison">
            <h3>{t('comparison.results.detailedAnalysis')}</h3>
            <div className="comparison-cards-grid">
              {comparisonResults.comparison_results.map((result, index) => (
                <div key={index} className="comparison-card">
                  <div className="card-header">
                    <h4>{result.crop_name}</h4>
                    <div className="confidence-badge">
                      {t('comparison.results.confidence', { confidence: result.recommendation_confidence })}
                    </div>
                  </div>

                  <div className="metrics-section">
                    <div className="metric-row">
                      <span className="metric-label">{t('comparison.metrics.resourceEfficiency')}</span>
                      <div className="metric-bar">
                        <div 
                          className="metric-fill" 
                          style={{ 
                            width: `${result.resource_efficiency_score}%`,
                            backgroundColor: getScoreColor(result.resource_efficiency_score)
                          }}
                        ></div>
                        <span className="metric-value">{result.resource_efficiency_score}</span>
                      </div>
                    </div>

                    <div className="metric-row">
                      <span className="metric-label">{t('comparison.metrics.economicViability')}</span>
                      <div className="metric-bar">
                        <div 
                          className="metric-fill" 
                          style={{ 
                            width: `${result.economic_viability_score}%`,
                            backgroundColor: getScoreColor(result.economic_viability_score)
                          }}
                        ></div>
                        <span className="metric-value">{result.economic_viability_score}</span>
                      </div>
                    </div>

                    <div className="metric-row">
                      <span className="metric-label">{t('comparison.metrics.sustainability')}</span>
                      <div className="metric-bar">
                        <div 
                          className="metric-fill" 
                          style={{ 
                            width: `${result.sustainability_index}%`,
                            backgroundColor: getScoreColor(result.sustainability_index)
                          }}
                        ></div>
                        <span className="metric-value">{result.sustainability_index}</span>
                      </div>
                    </div>

                    <div className="metric-row">
                      <span className="metric-label">{t('comparison.metrics.overallRisk')}</span>
                      <div className="metric-bar">
                        <div 
                          className="metric-fill risk-bar" 
                          style={{ 
                            width: `${result.risk_assessment.overall_risk}%`,
                            backgroundColor: getRiskColor(result.risk_assessment.overall_risk)
                          }}
                        ></div>
                        <span className="metric-value">{result.risk_assessment.overall_risk}%</span>
                      </div>
                    </div>
                  </div>

                  {/* Nutrient Requirements */}
                  <div className="nutrients-section">
                    <h5>{t('comparison.sections.nutrients')}</h5>
                    <div className="nutrients-grid">
                      <div className="nutrient-item">
                        <span className="nutrient-label">{t('comparison.nutrients.nitrogen')}</span>
                        <span className="nutrient-value">{result.nutrients['N (kg/ha)']?.toFixed(1) || '0'}</span>
                      </div>
                      <div className="nutrient-item">
                        <span className="nutrient-label">{t('comparison.nutrients.phosphorus')}</span>
                        <span className="nutrient-value">{result.nutrients['P₂O₅ (kg/ha)']?.toFixed(1) || '0'}</span>
                      </div>
                      <div className="nutrient-item">
                        <span className="nutrient-label">{t('comparison.nutrients.potassium')}</span>
                        <span className="nutrient-value">{result.nutrients['K₂O (kg/ha)']?.toFixed(1) || '0'}</span>
                      </div>
                      <div className="nutrient-item">
                        <span className="nutrient-label">{t('comparison.nutrients.total')}</span>
                        <span className="nutrient-value total">{result.total_nutrient_requirement}</span>
                      </div>
                    </div>
                  </div>

                  {/* Water Quality */}
                  <div className="water-section">
                    <h5>{t('comparison.sections.waterRequirements')}</h5>
                    <div className="water-grid">
                      <div className="water-item">
                        <span className="water-label">{t('comparison.water.ph')}</span>
                        <span className="water-value">{result.water_quality.pH?.toFixed(1) || 'N/A'}</span>
                      </div>
                      <div className="water-item">
                        <span className="water-label">{t('comparison.water.temperature')}</span>
                        <span className="water-value">{result.water_quality['Water Temperature (°C)']?.toFixed(1) || 'N/A'}°C</span>
                      </div>
                      <div className="water-item">
                        <span className="water-label">{t('comparison.water.turbidity')}</span>
                        <span className="water-value">{result.water_quality['Turbidity (NTU)']?.toFixed(1) || 'N/A'} NTU</span>
                      </div>
                    </div>
                  </div>

                  {/* Risk Breakdown */}
                  <div className="risk-breakdown">
                    <h5>{t('comparison.sections.riskAnalysis')}</h5>
                    <div className="risk-items">
                      <div className="risk-item">
                        <span className="risk-label">{t('comparison.risks.waterStress')}</span>
                        <span className="risk-value" style={{ color: getRiskColor(result.risk_assessment.water_stress) }}>
                          {result.risk_assessment.water_stress}%
                        </span>
                      </div>
                      <div className="risk-item">
                        <span className="risk-label">{t('comparison.risks.nutrientImbalance')}</span>
                        <span className="risk-value" style={{ color: getRiskColor(result.risk_assessment.nutrient_imbalance) }}>
                          {result.risk_assessment.nutrient_imbalance}%
                        </span>
                      </div>
                      <div className="risk-item">
                        <span className="risk-label">{t('comparison.risks.climateRisk')}</span>
                        <span className="risk-value" style={{ color: getRiskColor(result.risk_assessment.climate_suitability) }}>
                          {result.risk_assessment.climate_suitability}%
                        </span>
                      </div>
                    </div>
                  </div>

                  {result.fertilizer && (
                    <div className="fertilizer-section">
                      <h5>{t('comparison.sections.fertilizer')}</h5>
                      <div className="fertilizer-recommendation">{t(`fertilizers.${result.fertilizer}`, { defaultValue: result.fertilizer })}</div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default CropComparison;
