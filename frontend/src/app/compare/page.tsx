import { dharaClient } from "@/lib/data/client";
import { CityComparisonView } from "@/components/compare/city-comparison-view";

export default function ComparePage() {
  const { cities, delhiB0Raster } = dharaClient.getDeformation();
  return <CityComparisonView cities={cities} raster={delhiB0Raster} />;
}
