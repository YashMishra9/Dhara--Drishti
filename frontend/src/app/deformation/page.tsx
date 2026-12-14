import { dharaClient } from "@/lib/data/client";
import { DeformationWorkspace } from "@/components/deformation/deformation-workspace";

export default function DeformationPage() {
  const { cities, delhiB0Raster } = dharaClient.getDeformation();
  return <DeformationWorkspace cities={cities} delhiB0Raster={delhiB0Raster} />;
}
