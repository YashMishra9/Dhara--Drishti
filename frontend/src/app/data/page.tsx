import { dharaClient } from "@/lib/data/client";
import { DataCatalogueView } from "@/components/data/data-catalogue-view";
import deliverablesManifest from "@/../public/downloads/deliverables_manifest.json";

export default function DataCataloguePage() {
  const { epochs, cityInventories, gaps, licsarFrames, ph04, delhiB0Raster } =
    dharaClient.getCatalogue();
  return (
    <DataCatalogueView
      epochs={epochs}
      cityInventories={cityInventories}
      gaps={gaps}
      licsarFrames={licsarFrames}
      ph04={ph04}
      delhiB0Raster={delhiB0Raster}
      deliverables={deliverablesManifest}
    />
  );
}
