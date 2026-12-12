import { dharaClient } from "@/lib/data/client";
import { DataCatalogueView } from "@/components/data/data-catalogue-view";

export default function DataCataloguePage() {
  const { epochs, cityInventories, gaps, licsarFrames, ph04 } = dharaClient.getCatalogue();
  return (
    <DataCatalogueView
      epochs={epochs}
      cityInventories={cityInventories}
      gaps={gaps}
      licsarFrames={licsarFrames}
      ph04={ph04}
    />
  );
}
