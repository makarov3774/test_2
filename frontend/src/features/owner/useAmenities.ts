import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { fetchAmenitiesCatalog, ownerKeys } from './api';
import { AMENITIES, type AmenityOption } from '../../lib/constants';

export function useAmenities() {
  const query = useQuery({
    queryKey: ownerKeys.amenities,
    queryFn: fetchAmenitiesCatalog,
    staleTime: 5 * 60 * 1000,
  });

  const amenities = useMemo<AmenityOption[]>(() => {
    if (query.data && query.data.length > 0) {
      return query.data.map((item) => ({
        code: item.code,
        name: item.name,
        icon: item.icon,
      }));
    }
    return AMENITIES;
  }, [query.data]);

  const namesByCode = useMemo<Record<string, string>>(() => {
    const map: Record<string, string> = {};
    for (const item of amenities) {
      map[item.code] = item.name;
    }
    return map;
  }, [amenities]);

  return {
    amenities,
    namesByCode,
    isLoading: query.isLoading,
  };
}
