export interface WeaponBuild {
  id: number;
  weapon_name: string;
  weapon_type: string;
  game_mode: string;
  loadout_code: string;
  tags: string;
  description: string;
  image_url: string;
  author: string;
  is_active: boolean;
  sort_order: number;
}
